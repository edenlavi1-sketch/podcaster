"""Tests for the app shell (design-ui.md section 2, phase 0): the uv stand-in (app/launchers/uv.cs), the tool environment
(app/appenv.py) and the build helpers (app/build_app.py). Run: python -m unittest discover tests -v
The uv.exe tests compile it with Windows' own C# compiler and are skipped where that isn't available."""
import ctypes
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

APP = Path(__file__).parent.parent / "app"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, APP / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


appenv = _load("appenv")
build_app = _load("build_app")
site_fix = _load("site_fix")
CSC = build_app.CSC


@unittest.skipUnless(sys.platform == "win32" and CSC.is_file(), "needs Windows and its .NET Framework C# compiler")
class UvStandIn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        cls.uv = d / "uv.exe"
        build_app.compile_cs(APP / "launchers" / "uv.cs", cls.uv)
        cls.echo = d / "echo args.py"
        cls.echo.write_text("import json, sys\nprint(json.dumps(sys.argv[1:]))\n", encoding="utf-8")
        cls.env = {**os.environ, "PODCASTER_PYTHON": sys.executable, "PYTHONIOENCODING": "utf-8"}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def uv_run(self, *args):
        return subprocess.run([str(self.uv), *args], env=self.env, capture_output=True, text=True, encoding="utf-8")

    def test_arguments_reach_the_script_unchanged(self):
        args = ["plain", "two words", 'quo"te', "trail\\", 'back\\\\slash "q"', "", "שלום עולם", "C:\\dir with space\\",
                "--work", "a=b"]
        r = self.uv_run("run", str(self.echo), *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), args)

    def test_exit_code_is_passed_back(self):
        script = Path(self.tmp.name) / "exit7.py"
        script.write_text("import sys\nsys.exit(7)\n", encoding="utf-8")
        self.assertEqual(self.uv_run("run", str(script)).returncode, 7)

    def test_harmless_options_are_skipped(self):
        r = self.uv_run("run", "-q", "--no-project", str(self.echo), "x")
        self.assertEqual((r.returncode, json.loads(r.stdout)), (0, ["x"]))

    def test_other_commands_and_options_refuse_clearly(self):
        for args in (["tool", "dir"], ["cache", "dir"], ["run", "--with", "edge-tts", "x.py"], ["run"], []):
            r = self.uv_run(*args)
            self.assertEqual(r.returncode, 2, args)
            self.assertIn("Podcaster stand-in", r.stderr)

    def test_launcher_compiles(self):
        out = Path(self.tmp.name) / "Podcaster.exe"
        build_app.compile_cs(APP / "launchers" / "Podcaster.cs", out, winexe=True)
        self.assertIn("mscoree.dll", build_app.pe_imports(out))

    def test_pe_imports_reads_the_import_table(self):
        self.assertEqual(build_app.pe_imports(self.uv), ["mscoree.dll"])
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "uv.exe").write_bytes(self.uv.read_bytes())
            self.assertEqual(build_app.missing_dlls(Path(t)), {})   # .NET's loader is part of Windows

    def test_version(self):
        r = self.uv_run("--version")
        self.assertEqual(r.returncode, 0)
        self.assertIn("stand-in", r.stdout)

    def assert_ends_with_uv(self, cmd: list[str], env: dict, pid_file: Path) -> None:
        p = subprocess.Popen(cmd, env=env)
        for _ in range(300):
            if pid_file.exists() and pid_file.read_text():
                break
            time.sleep(0.05)
        child = int(pid_file.read_text())
        k32 = ctypes.windll.kernel32
        handle = k32.OpenProcess(0x00100001, False, child)   # SYNCHRONIZE | PROCESS_TERMINATE
        self.assertTrue(handle, "the script's process wasn't found")
        try:
            p.kill()   # what the app's Cancel does
            p.wait(10)
            ended = k32.WaitForSingleObject(handle, 10000) == 0
            if not ended:
                k32.TerminateProcess(handle, 1)
            self.assertTrue(ended, "the script kept running after uv.exe ended")
        finally:
            k32.CloseHandle(handle)

    def test_ending_uv_ends_a_python_script(self):
        d = Path(self.tmp.name)
        pid_file = d / "pid_py.txt"
        script = d / "sleep.py"
        script.write_text(f"import os, time\nopen({str(pid_file)!r}, 'w').write(str(os.getpid()))\ntime.sleep(60)\n",
                          encoding="utf-8")
        self.assert_ends_with_uv([str(self.uv), "run", str(script)], self.env, pid_file)

    def test_ending_uv_ends_the_script(self):
        """The app's Cancel ends uv.exe; the script must end with it. The "Python" here is a small program that writes its
        process id and waits, as the app's own python.exe would run a long tool."""
        d = Path(self.tmp.name)
        (d / "sleeper.cs").write_text(
            "using System; using System.IO; using System.Diagnostics; using System.Threading;\n"
            "static class S { static void Main(string[] a) {\n"
            "  File.WriteAllText(a[a.Length - 1], Process.GetCurrentProcess().Id.ToString()); Thread.Sleep(60000); } }\n",
            encoding="utf-8")
        build_app.compile_cs(d / "sleeper.cs", d / "sleeper.exe")
        pid_file = d / "pid.txt"
        p = subprocess.Popen([str(self.uv), "run", "tool.py", str(pid_file)],
                             env={**self.env, "PODCASTER_PYTHON": str(d / "sleeper.exe")})
        for _ in range(200):
            if pid_file.exists() and pid_file.read_text():
                break
            time.sleep(0.05)
        child = int(pid_file.read_text())
        k32 = ctypes.windll.kernel32
        handle = k32.OpenProcess(0x00100001, False, child)   # SYNCHRONIZE | PROCESS_TERMINATE
        self.assertTrue(handle, "the script's process wasn't found")
        try:
            p.kill()   # what the app's Cancel does
            p.wait(10)
            ended = k32.WaitForSingleObject(handle, 10000) == 0
            if not ended:
                k32.TerminateProcess(handle, 1)
            self.assertTrue(ended, "the script kept running after uv.exe ended")
        finally:
            k32.CloseHandle(handle)


class ToolEnv(unittest.TestCase):
    def fake_app(self, d: Path) -> Path:
        for f in ("python/python.exe", "python/uv.exe", "tesseract/tesseract.exe", "tools/run_pipeline.py"):
            (d / f).parent.mkdir(parents=True, exist_ok=True)
            (d / f).write_text("")
        return d

    def test_app_folder_puts_stand_in_and_tesseract_first(self):
        with tempfile.TemporaryDirectory() as t:
            root = self.fake_app(Path(t))
            real = [r"C:\real\uv", r"C:\Windows"] if os.name == "nt" else ["/real/uv", "/usr/bin"]   # PATH's own separator
            env = appenv.tool_env({"PATH": os.pathsep.join(real), "PYTHONPATH": "x", "PODCASTER_PYTHON": "C:/other/python.exe",
                                   "TESSDATA_PREFIX": "C:/theirs/tessdata"}, root=root, output="D:/out")
            self.assertEqual(env["PATH"].split(os.pathsep)[:3],
                             [str(root / "python"), str(root / "tesseract"), real[0]])
            self.assertEqual(env["TESSERACT_CMD"], str(root / "tesseract" / "tesseract.exe"))
            self.assertEqual(env["PODCASTER_OUTPUT"], "D:/out")
            self.assertEqual((env["PYTHONNOUSERSITE"], env["PYTHONUTF8"]), ("1", "1"))
            self.assertNotIn("PYTHONPATH", env)
            self.assertNotIn("PODCASTER_PYTHON", env)
            self.assertEqual(env["TESSDATA_PREFIX"], str(root / "tesseract" / "tessdata"))
            self.assertEqual(appenv.python_exe(root), str(root / "python" / "python.exe"))

    def test_keys_replace_every_existing_gemini_key(self):
        base = {"PATH": "", "GEMINI_API_KEY": "old", "GEMINI_API_KEY_3": "old3", "OTHER": "kept"}
        env = appenv.tool_env(base, root=Path(tempfile.gettempdir()) / "no-such-app", keys=["k1", " ", "k2"])
        self.assertEqual({k: v for k, v in env.items() if k.startswith("GEMINI")},
                         {"GEMINI_API_KEY": "k1", "GEMINI_API_KEY_2": "k2"})
        self.assertEqual(env["OTHER"], "kept")

    def test_keys_untouched_when_not_given(self):
        env = appenv.tool_env({"PATH": "", "GEMINI_API_KEY": "mine"}, root=Path(tempfile.gettempdir()) / "no-such-app")
        self.assertEqual(env["GEMINI_API_KEY"], "mine")

    def test_repo_checkout_keeps_this_python_and_path(self):
        with tempfile.TemporaryDirectory() as t:
            env = appenv.tool_env({"PATH": r"C:\a;C:\b"}, root=Path(t))
            self.assertEqual(env["PATH"], r"C:\a;C:\b")
            self.assertNotIn("TESSERACT_CMD", env)
            self.assertEqual(appenv.python_exe(Path(t)), sys.executable)

    def test_tool_cmd_finds_the_tool_by_name(self):
        with tempfile.TemporaryDirectory() as t:
            root = self.fake_app(Path(t))
            self.assertEqual(appenv.tool_cmd("run_pipeline.py", "import", "a b.docx", root=root),
                             [str(root / "python" / "python.exe"), str(root / "tools" / "run_pipeline.py"), "import", "a b.docx"])


class SiteFix(unittest.TestCase):
    """app/site_fix.py, installed as the app Python's sitecustomize: tools start as they do in a terminal."""

    class Flags:
        def __init__(self, safe_path, utf8_mode=1):
            self.safe_path, self.utf8_mode = safe_path, utf8_mode

    def test_script_folder_goes_first_when_python_leaves_it_out(self):
        with tempfile.TemporaryDirectory() as t:
            script = Path(t) / "tool.py"
            script.write_text("")
            path = ["python313.zip", "."]
            site_fix.restore([str(script)], path, self.Flags(safe_path=True))
            self.assertEqual(path, [os.path.dirname(os.path.abspath(script)), "python313.zip", "."])

    def test_nothing_added_when_python_adds_it_itself_or_for_dash_c(self):
        with tempfile.TemporaryDirectory() as t:
            script = Path(t) / "tool.py"
            script.write_text("")
            for argv, safe in (([str(script)], False), (["-c"], True), ([], True)):
                path = ["x"]
                site_fix.restore(argv, path, self.Flags(safe_path=safe))
                self.assertEqual(path, ["x"], argv)

    def test_output_becomes_utf8_through_a_pipe(self):
        """A Python printing to a pipe in the Windows code page writes Hebrew as UTF-8 once site_fix has run."""
        code = (f"import runpy; runpy.run_path({str(APP / 'site_fix.py')!r}); import sys; "
                "sys.stdout.write('\\u05e9\\u05dc\\u05d5\\u05dd'); sys.stdout.flush()")
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
        r = subprocess.run([sys.executable, "-X", "utf8=0", "-c", code], env=env, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.decode("utf-8"), "\u05e9\u05dc\u05d5\u05dd")


class BuildHelpers(unittest.TestCase):
    def test_pth_gets_site_packages_and_import_site(self):
        with tempfile.TemporaryDirectory() as t:
            pth = Path(t) / "python313._pth"
            pth.write_text("python313.zip\n.\n\n# Uncomment to run site.main() automatically\n#import site\n", encoding="utf-8")
            build_app.patch_pth(Path(t))
            lines = pth.read_text(encoding="utf-8").splitlines()
            self.assertEqual(lines[:2], ["python313.zip", "."])
            self.assertEqual(lines[-2:], ["Lib\\site-packages", "import site"])
            self.assertNotIn("#import site", lines)
            self.assertEqual(build_app.python_tag(Path(t)), "3.13")

    def test_prune_removes_only_unused_files(self):
        keep = ["cv2/cv2.pyd", "numpy/core.py", "symspellpy/frequency_dictionary_en_82_765.txt", "lxml/etree.pyd",
                "numpy-2.5.5.dist-info/METADATA"]
        drop = ["cv2/opencv_videoio_ffmpeg510_64.dll", "numpy/_core/tests/test_x.py", "numpy/_core/include/numpy/a.h",
                "numpy/__init__.pyi", "symspellpy/frequency_bigramdictionary_en_243_342.txt", "lxml/includes/x.h",
                "numpy-2.5.5.dist-info/RECORD"]
        with tempfile.TemporaryDirectory() as t:
            site = Path(t)
            for f in keep + drop:
                (site / f).parent.mkdir(parents=True, exist_ok=True)
                (site / f).write_bytes(b"12345")
            self.assertEqual(build_app.prune(site), 5 * len(drop))
            self.assertEqual(sorted(f for f in keep + drop if (site / f).exists()), sorted(keep))

    def test_pins_read_the_requirements_file(self):
        p = build_app.pins()
        self.assertEqual(p["pymupdf"], "2.2")
        self.assertEqual(p["opencv_python_headless"], "5.1.0.95")
        self.assertEqual(p["velopack"], "1.2.161")   # the installer's updates
        self.assertEqual(len(p), 9)

    def test_offline_copy_takes_exact_versions_only(self):
        with tempfile.TemporaryDirectory() as t:
            src, site = Path(t) / "src", Path(t) / "site"
            site.mkdir()
            for name, version in build_app.pins().items():
                info = src / f"{name}-{version}.dist-info"
                info.mkdir(parents=True)
                (src / name).mkdir()
                (src / name / "__init__.py").write_text("x")
                (info / "RECORD").write_text(f"{name}/__init__.py,sha256=x,1\n{name}/__pycache__/a.pyc,,\n"
                                             f"{info.name}/RECORD,,\n", encoding="utf-8")
            build_app.copy_packages(src, site)
            self.assertTrue((site / "pymupdf" / "__init__.py").is_file())
            self.assertTrue((site / "numpy-2.5.5.dist-info" / "RECORD").is_file())
            (src / "numpy-2.5.5.dist-info").rename(src / "numpy-2.5.4.dist-info")
            with self.assertRaises(SystemExit) as e:
                build_app.copy_packages(src, site)
            self.assertIn("numpy==2.5.5 is needed", str(e.exception))

    def test_notices_name_every_part(self):
        with tempfile.TemporaryDirectory() as t:
            ff = Path(t) / "python/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe"
            ff.parent.mkdir(parents=True)
            ff.write_bytes(b"")
            build_app.write_notices(Path(t), "python-3.13.14-embed-amd64.zip", "abc1234")
            text = (Path(t) / "THIRD-PARTY-NOTICES.txt").read_text(encoding="utf-8")
            for word in ["pymupdf 2.2 - AGPL-3.0", "Tesseract", "ffmpeg-win-x86_64-v9.0.2.exe", "GPL-3.0", "msvcp140",
                         "python-3.13.14-embed-amd64.zip", "commit abc1234", "AGPL v3", "qrcode.js", "common_words.txt"]:
                self.assertIn(word, text)
        repo = Path(build_app.REPO)
        for f in ("LICENSE", "THIRD-PARTY-NOTICES.md", "licenses/AGPL-3.0.txt", "licenses/GPL-3.0.txt"):
            self.assertTrue((repo / f).is_file(), f)   # copied into every app folder

    def test_prune_list_covers_pymupdf_extras(self):
        with tempfile.TemporaryDirectory() as t:
            site = Path(t)
            for f in ("pymupdf/layout/resources/onnx/m.onnx", "pymupdf/mupdf-devel/include/a.h", "pymupdf/_mupdf.pyd"):
                (site / f).parent.mkdir(parents=True, exist_ok=True)
                (site / f).write_bytes(b"1")
            build_app.prune(site)
            self.assertEqual(sorted(p.name for p in (site / "pymupdf").iterdir()), ["_mupdf.pyd"])

    def test_missing_cpp_runtime_is_copied_into_the_part_that_needs_it(self):
        with tempfile.TemporaryDirectory() as t:
            root, sys32 = Path(t) / "app", Path(t) / "System32"
            for f in ("python/python.exe", "python/Lib/site-packages/pymupdf/_mupdf.pyd", "tesseract/tesseract.exe"):
                (root / f).parent.mkdir(parents=True, exist_ok=True)
                (root / f).write_bytes(b"")
            sys32.mkdir()
            (sys32 / "msvcp140.dll").write_bytes(b"")
            fake = {"_mupdf.pyd": ["msvcp140.dll", "kernel32.dll", "python3.dll"], "python.exe": ["python3.dll"],
                    "tesseract.exe": ["libgone.dll"]}
            real = build_app.pe_imports
            build_app.pe_imports = lambda f: fake.get(f.name, [])
            try:
                copied, still = build_app.bundle_runtime(root, sys32)
            finally:
                build_app.pe_imports = real
            self.assertEqual(copied, ["python/msvcp140.dll"])
            self.assertTrue((root / "python" / "msvcp140.dll").is_file())
            self.assertEqual([s.split()[0] for s in still], ["libgone.dll", "python3.dll"])

    def test_tesseract_copy_takes_the_program_dlls_configs_and_two_languages(self):
        with tempfile.TemporaryDirectory() as t:
            src, extra, dst = Path(t) / "Tesseract-OCR", Path(t) / "extra", Path(t) / "out"
            for f in ("tesseract.exe", "libtesseract-5.dll", "text2image.exe", "tessdata/eng.traineddata",
                      "tessdata/osd.traineddata", "tessdata/configs/tsv", "LICENSE"):
                (src / f).parent.mkdir(parents=True, exist_ok=True)
                (src / f).write_text("x")
            extra.mkdir()
            with self.assertRaises(SystemExit):   # heb missing
                build_app.copy_tesseract(src, dst)
            (extra / "heb.traineddata").write_text("x")
            build_app.copy_tesseract(src, dst, extra)
            got = sorted(str(p.relative_to(dst)).replace("\\", "/") for p in dst.rglob("*") if p.is_file())
            self.assertEqual(got, ["LICENSE", "libtesseract-5.dll", "tessdata/configs/tsv", "tessdata/eng.traineddata",
                                   "tessdata/heb.traineddata", "tesseract.exe"])


class Version(unittest.TestCase):
    """The release flow (checklists.md, "Releasing a new version"): app/VERSION is MAJOR.MINOR, above the old 0.YYYYMMDD
    builds, and the release notes' first heading names it."""

    def test_version_file_and_release_notes(self):
        import re
        mm = (APP / "VERSION").read_text(encoding="utf-8").strip()
        self.assertRegex(mm, r"^\d+\.\d+$")
        key = lambda v: tuple(int(x) for x in re.findall(r"\d+", v))   # as server.version_key
        self.assertGreater(key(mm + ".1"), key("0.20261222.7"))         # the last release before the version file
        first = next(l for l in (APP / "release-notes.md").read_text(encoding="utf-8").splitlines() if l.startswith("## "))
        self.assertEqual(first, f"## What's new in {mm}")


class DoctorPython(unittest.TestCase):
    """The self-check's probes run where the tools' packages are (reported bug, 2026-12-23: a repo checkout started with a
    Python that never runs a tool was reported as missing every package)."""

    def test_app_folder_uses_its_own_python(self):
        sys.path.insert(0, str(APP))
        main = _load("main")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "python").mkdir()
            (root / "python" / "python.exe").write_text("")
            self.assertEqual(main.probe_python(root), [str(root / "python" / "python.exe")])

    def test_repo_checkout_uses_the_tools_packages_through_uv(self):
        sys.path.insert(0, str(APP))
        cmd = _load("main").probe_python(APP.parent)
        self.assertEqual(cmd[:3], ["uv", "run", "--no-project"])
        self.assertEqual(cmd[-1], "python")
        withs = [cmd[i + 1] for i, x in enumerate(cmd) if x == "--with"]
        self.assertEqual(withs, ["pymupdf", "opencv-python-headless", "numpy", "symspellpy", "python-docx", "lxml",
                                 "imageio-ffmpeg"])     # app/requirements-app.txt, unpinned, without velopack


if __name__ == "__main__":
    unittest.main()
