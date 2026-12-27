"""Tests for the app on macOS (decisions.md: a Mac version, stage 1 "runs from the code"): settings and keys, notifications,
the Trash, Finder, this Mac's processor and graphics, Cancel ending a whole job, the extras, and the page's Mac words.
Most run on any system with the system calls replaced; the ones that need a real Mac are skipped elsewhere.
Run: python -m unittest discover tests -v"""
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path, PurePosixPath
from unittest import mock

APP = Path(__file__).parent.parent / "app"
sys.path.insert(0, str(APP))
TMP = tempfile.TemporaryDirectory()
os.environ.setdefault("PODCASTER_SETTINGS_DIR", str(Path(TMP.name) / "settings"))
os.environ.setdefault("PODCASTER_KEY_PREFIX", "PodcasterUnitTest/gemini/")   # never the real keys
os.environ.setdefault("PODCASTER_NO_RECYCLE", "1")
os.environ.setdefault("PODCASTER_COUNTER_CONFIG", str(Path(TMP.name) / "no-form.json"))

import extras  # noqa: E402
import server  # noqa: E402
import store  # noqa: E402

MAC = sys.platform == "darwin"


def _load_fresh(name: str, platform: str):
    """A new copy of app/NAME.py as it loads on PLATFORM (for its module-level `if sys.platform` choices)."""
    spec = importlib.util.spec_from_file_location(f"{name}_as_{platform}", APP / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    with mock.patch.object(sys, "platform", platform), mock.patch.dict(os.environ, {"PODCASTER_KEYS_FILE": ""}):
        spec.loader.exec_module(mod)
    return mod


class Places(unittest.TestCase):
    def test_settings_go_to_application_support_on_a_mac(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"PODCASTER_SETTINGS_DIR": ""}), \
                mock.patch.object(sys, "platform", "darwin"), mock.patch.object(Path, "home", return_value=Path(home)):
            self.assertEqual(store.settings_dir(), Path(home) / "Library" / "Application Support" / "Podcaster")
            self.assertTrue(store.settings_dir().is_dir())
            with mock.patch.dict(os.environ, {"PODCASTER_EXTRAS_DIR": ""}):
                self.assertEqual(extras.base_dir(), Path(home) / "Library" / "Application Support" / "Podcaster" / "extras")

    def test_google_drive_for_desktop_on_a_mac(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.object(sys, "platform", "darwin"), \
                mock.patch.object(Path, "home", return_value=Path(home)):
            self.assertIsNone(server.drive_folder())
            drive = Path(home) / "Library" / "CloudStorage" / "GoogleDrive-someone@example.com" / "My Drive"
            drive.mkdir(parents=True)
            self.assertEqual(server.drive_folder(), str(drive))


class Keys(unittest.TestCase):
    def test_keychain_gets_the_key_on_stdin_never_in_a_command_line(self):
        mac_store = _load_fresh("store", "darwin")
        secret = "AIzaNeverOnTheCommandLine000000000000"
        calls = []

        def fake_run(cmd, input=None, **kw):
            calls.append((cmd, input))
            out = secret + "\n" if cmd[1] == "find-generic-password" else ""
            return subprocess.CompletedProcess(cmd, 0, out, "")
        with mock.patch.object(mac_store.subprocess, "run", fake_run):
            mac_store._write("PodcasterUnitTest/gemini/1", secret)
        self.assertTrue(all(secret not in " ".join(cmd) for cmd, _ in calls))
        add = next(stdin for cmd, stdin in calls if cmd[:2] == ["/usr/bin/security", "-i"])
        self.assertIn(secret.encode().hex(), add)
        self.assertNotIn(secret, add)

    def test_keychain_list_ends_at_the_first_missing_number(self):
        mac_store = _load_fresh("store", "darwin")
        have = {"P/1": "k1", "P/2": "k2", "P/4": "k4"}

        def fake_run(cmd, input=None, **kw):
            target = cmd[cmd.index("-s") + 1]
            return subprocess.CompletedProcess(cmd, 0 if target in have else 44, have.get(target, "") + "\n", "")
        with mock.patch.object(mac_store.subprocess, "run", fake_run):
            self.assertEqual(mac_store._enum("P/"), {"P/1": "k1", "P/2": "k2"})

    def test_keys_file_is_for_the_user_only(self):
        if os.name == "nt":
            self.skipTest("file modes are POSIX")
        file_store = _load_fresh("store", "linux")
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"PODCASTER_SETTINGS_DIR": d}):
            file_store._write("P/1", "k1")
            self.assertEqual((Path(d) / "keys.json").stat().st_mode & 0o777, 0o600)
            self.assertEqual(file_store._enum("P/"), {"P/1": "k1"})

    @unittest.skipUnless(MAC, "needs the macOS Keychain")
    def test_real_keychain_round_trip(self):
        if store.__dict__.get("SECURITY") is None:
            self.skipTest("PODCASTER_KEYS_FILE is set: keys.json instead of the Keychain")
        with mock.patch.dict(os.environ, {"PODCASTER_KEY_PREFIX": "PodcasterUnitTestMac/gemini/"}):
            try:
                store.set_keys(["AIzaMacFirst000000000000000000000000", "AIzaMacSecond00000000000000000000000"])
                self.assertEqual(store.keys(), ["AIzaMacFirst000000000000000000000000", "AIzaMacSecond00000000000000000000000"])
                store.set_keys(["AIzaMacSecond00000000000000000000000"])
                self.assertEqual(store.keys(), ["AIzaMacSecond00000000000000000000000"])
            finally:
                store.set_keys([])
            self.assertEqual(store.keys(), [])


class Desktop(unittest.TestCase):
    def test_notification_words_are_arguments_not_script(self):
        with mock.patch.object(sys, "platform", "darwin"), mock.patch.dict(os.environ, {"PODCASTER_NO_NOTIFY": ""}), \
                mock.patch.object(server.subprocess, "Popen") as popen:
            server.notify('Done "now"', "it's ready; end tell")
        cmd = popen.call_args.args[0]
        self.assertEqual(cmd, ["/usr/bin/osascript", "-e", server.MAC_NOTIFY, 'Done "now"', "it's ready; end tell"])

    def test_open_folder_uses_finder(self):
        with mock.patch.object(sys, "platform", "darwin"), mock.patch.object(server.subprocess, "Popen") as popen:
            folder = Path("/tmp/some folder")
            server.open_folder(folder)
        self.assertEqual(popen.call_args.args[0], ["/usr/bin/open", str(folder)])   # str: the tests also run on Windows

    def test_recycle_moves_to_the_trash_and_deletes_if_that_fails(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sys, "platform", "darwin"), \
                mock.patch.dict(os.environ, {"PODCASTER_NO_RECYCLE": ""}):
            f = Path(d) / "x.txt"
            f.write_text("x")

            def trashed(cmd, **kw):
                self.assertEqual(cmd[:4], ["/usr/bin/osascript", "-l", "JavaScript", "-e"])
                self.assertEqual(cmd[5], str(f.resolve()))
                f.unlink()   # what the Trash does
                return subprocess.CompletedProcess(cmd, 0, "ok\n", "")
            with mock.patch.object(server.subprocess, "run", trashed):
                server.recycle(f)
            self.assertFalse(f.exists())
            f.write_text("x")
            with mock.patch.object(server.subprocess, "run", side_effect=OSError("no osascript")):
                server.recycle(f)   # the Trash isn't there: deleted, as before
            self.assertFalse(f.exists())

    @unittest.skipUnless(MAC and os.environ.get("PODCASTER_TEST_TRASH"), "puts a file in the real Trash: PODCASTER_TEST_TRASH=1")
    def test_real_trash(self):
        with tempfile.TemporaryDirectory(dir=Path.home()) as d, mock.patch.dict(os.environ, {"PODCASTER_NO_RECYCLE": ""}):
            f = Path(d) / "podcaster-trash-test.txt"
            f.write_text("x")
            with mock.patch.object(Path, "unlink", side_effect=AssertionError("deleted, not moved to the Trash")):
                server.recycle(f)   # (the Trash itself can't be listed without Full Disk Access)
            self.assertFalse(f.exists())


class Machine(unittest.TestCase):
    PROFILER = """{"SPDisplaysDataType": [{"_name": "Apple M2", "sppci_model": "Apple M2", "sppci_cores": "10"},
                                         {"_name": "Radeon", "sppci_model": "AMD Radeon Pro 5500M", "spdisplays_vram": "8 GB"}]}"""

    def test_sysctl_and_system_profiler(self):
        answers = {"machdep.cpu.brand_string": "Apple M2", "hw.physicalcpu": "8", "hw.logicalcpu": "8", "hw.memsize": str(16 * 2**30)}

        def fake_run(cmd, **kw):
            out = self.PROFILER if cmd[0].endswith("system_profiler") else answers.get(cmd[-1], "")
            return subprocess.CompletedProcess(cmd, 0, out, "")
        with mock.patch.object(server.subprocess, "run", fake_run):
            info = server.detect_mac({"cpu": "arm", "cores": 1, "threads": 1, "ram": 0, "gpus": []})
        self.assertEqual((info["cpu"], info["cores"], info["threads"], info["ram"]), ("Apple M2", 8, 8, 16 * 2**30))
        self.assertEqual([(g["name"], g["vram"]) for g in info["gpus"]],
                         [("Apple M2", 16 * 2**30), ("AMD Radeon Pro 5500M", 8 * 2**30)])   # Apple: unified memory
        self.assertIn("Apple M2 (8 cores, 8 threads) · RAM: 16 GB", server.machine_line(info))

    def test_sizes(self):
        self.assertEqual(server.mac_size("1536 MB"), 1536 * 2**20)
        self.assertEqual(server.mac_size("8 GB"), 8 * 2**30)
        self.assertEqual(server.mac_size(""), 0)

    def test_report_names_the_system(self):
        with mock.patch.object(sys, "platform", "darwin"), mock.patch.object(server.platform, "mac_ver", return_value=("15.2", "", "")):
            self.assertTrue(server.os_line().startswith("macOS: 15.2 ("))
        with mock.patch.object(sys, "platform", "win32"):
            self.assertTrue(server.os_line().startswith("Windows: "))

    @unittest.skipUnless(MAC, "needs a Mac")
    def test_real_mac(self):
        info = server.detect_machine()
        self.assertTrue(info["cpu"] and info["ram"] > 2**30)


@unittest.skipIf(os.name == "nt", "Windows ends the tree with taskkill (tested on Windows)")
class Cancel(unittest.TestCase):
    def test_cancel_ends_what_the_job_started(self):
        """A step starts uv, which starts the tool: Cancel must end the tool too, not only the first process."""
        with tempfile.TemporaryDirectory() as d:
            pidfile = Path(d) / "child.pid"
            child = "import time; time.sleep(60)"
            parent = (f"import subprocess, sys, time; p = subprocess.Popen([sys.executable, '-c', {child!r}]); "
                      f"open({str(pidfile)!r}, 'w').write(str(p.pid)); print('started', flush=True); p.wait()")
            job = server.Job("t", [sys.executable, "-c", parent], Path(d), dict(os.environ))
            import threading
            threading.Thread(target=job.run, daemon=True).start()
            for _ in range(100):
                if pidfile.is_file() and pidfile.read_text():
                    break
                time.sleep(0.05)
            pid = int(pidfile.read_text())
            job.cancel()
            for _ in range(100):
                if job.ended:
                    break
                time.sleep(0.05)
            for _ in range(40):   # the grandchild, ended by its process group
                try:
                    os.kill(pid, 0)
                except ProcessLookupError:
                    break
                time.sleep(0.05)
            else:
                os.kill(pid, 9)
                self.fail("the tool the job started kept running after Cancel")
            self.assertTrue(job.cancelled)


class Extras(unittest.TestCase):
    def test_audio_cpp_download_is_windows_only(self):
        with mock.patch.object(sys, "platform", "darwin"):
            self.assertFalse(extras.available("audiocpp"))
            self.assertFalse(extras.available("crisperwhisper"))   # it needs audio.cpp
            self.assertTrue(all(x["available"] is False for x in extras.status()))
            with self.assertRaises(OSError):
                extras.install("audiocpp", report=lambda *_: None)
        with mock.patch.object(sys, "platform", "win32"):
            self.assertTrue(all(extras.available(x) for x in extras.EXTRAS))


class PageWords(unittest.TestCase):
    def test_every_mac_word_has_its_windows_word_in_all_three_languages(self):
        js = (APP / "ui" / "app.js").read_text(encoding="utf-8")
        mac = re.findall(r"\b(\w+)_mac: ", js)
        self.assertTrue(mac)
        for k in set(mac):
            self.assertEqual(mac.count(k), 3, f"{k}_mac: English, Hebrew and Arabic")
            self.assertGreaterEqual(len(re.findall(rf"\b{k}: ", js)), 3, f"{k}: the word the Mac form replaces")
        self.assertNotIn("Windows", " ".join(re.findall(r"\w+_mac: (\"[^\"]*\")", js)))


class MacApp(unittest.TestCase):
    """app/make_mac_app.py: Podcaster.app, a stay-open AppleScript applet that runs Podcaster.command."""
    def setUp(self):
        spec = importlib.util.spec_from_file_location("make_mac_app", APP / "make_mac_app.py")
        self.mk = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mk)

    def test_folder_names_are_safe_in_the_applet(self):
        src = self.mk.applet_source(PurePosixPath('/Users/x/My "odd" folder\\podcaster'))   # a Mac path, on any system
        self.assertIn('property repo : "/Users/x/My \\"odd\\" folder\\\\podcaster"', src)
        self.assertNotIn("@REPO@", src)
        self.assertNotIn("@LOG@", src)
        # every shell command gets the folder through `quoted form of`, never pasted in
        self.assertNotRegex(src, r'do shell script "[^"]*" & repo')

    def test_the_icon_is_in_the_repo(self):
        icns = APP / "launchers" / "podcaster.icns"
        self.assertEqual(icns.read_bytes()[:4], b"icns")

    @unittest.skipUnless(MAC and Path("/usr/bin/osacompile").exists(), "osacompile is part of macOS")
    def test_build_makes_a_signed_app_with_our_icon(self):
        import plistlib
        with tempfile.TemporaryDirectory() as d:
            app = self.mk.build(Path(d))
            plist = plistlib.loads((app / "Contents" / "Info.plist").read_bytes())
            self.assertEqual((plist["CFBundleName"], plist["CFBundleIdentifier"]), ("Podcaster", "org.podcaster.mac"))
            self.assertTrue(plist["OSAAppletStayOpen"])
            self.assertNotIn("CFBundleIconName", plist)
            self.assertFalse([k for k in plist if k.endswith("UsageDescription")])
            res = app / "Contents" / "Resources"
            self.assertEqual((res / "applet.icns").read_bytes(), (APP / "launchers" / "podcaster.icns").read_bytes())
            self.assertFalse((res / "Assets.car").exists())
            r = subprocess.run(["/usr/bin/codesign", "--verify", "--deep", str(app)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.mk.build(Path(d))   # again: replaces its own app
            (Path(d) / "other").mkdir()
            (Path(d) / "other" / "Podcaster.app").mkdir()
            with self.assertRaises(SystemExit):   # never replaces an app it didn't make
                self.mk.build(Path(d) / "other")


@unittest.skipUnless(MAC, "the launcher is for a Mac")
class Launcher(unittest.TestCase):
    def test_command_file_is_executable_bash(self):
        for cmd in (APP / "launchers" / "Podcaster.command", APP / "launchers" / "Make Podcaster App.command",
                    APP.parent / "install-mac.sh"):
            name = cmd.name
            self.assertTrue(os.access(cmd, os.X_OK), f"{name} must be executable (git keeps the bit)")
            r = subprocess.run(["/bin/bash", "-n", str(cmd)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
