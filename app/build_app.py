"""Lay out the Podcaster app folder (design-ui.md section 2: the tools are copied untouched). Windows only.

    python app/build_app.py --out dist/Podcaster --python-zip python-3.13.N-embed-amd64.zip --tesseract "C:/Program Files/Tesseract-OCR"
        [--wheels DIR]         install the packages from local wheel files only (no download)
        [--site-packages DIR]  copy the pinned packages from a Python that already has them (no download; each version
                               must match app/requirements-app.txt): an offline build on a weak connection
        [--tessdata DIR]       take eng/heb .traineddata from here when the Tesseract folder lacks one
    --tesseract may be left out for a trial build: the self-check then reports Tesseract missing.

Result:
    OUT/Podcaster.exe                 launcher (app/launchers/Podcaster.cs)
    OUT/python/                       the official embeddable Python + Lib/site-packages (app/requirements-app.txt, exact
                                      versions, --no-deps) + uv.exe (app/launchers/uv.cs); files the code never loads removed
    OUT/tesseract/                    tesseract.exe, its DLLs, tessdata/eng, heb + configs (the same files as the install)
    OUT/tools/, OUT/skills/, OUT/app/ copied from the repo as they are
    OUT/build-info.json               versions and sizes
    OUT/THIRD-PARTY-NOTICES.txt       what is inside, its licence and where its source is
Checks: every DLL a file in OUT imports is in OUT or part of Windows; missing Microsoft C++ runtime DLLs (msvcp140.dll for
PyMuPDF) are copied from the build machine; anything else missing stops the build.
Then: OUT/python/python.exe OUT/app/main.py --doctor  (checks the folder).
Downloads (embeddable Python, wheels, Tesseract) happen on the build machine (GitHub Actions), not here: downloads.md.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CSC = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
LANGS = ("eng", "heb")
# Files the code never loads (design-ui.md 9.2): left out of site-packages. Globs relative to site-packages.
PRUNE = [
    "pymupdf/layout", "pymupdf/mupdf-devel",           # 2.2's layout models (pymupdf4llm) and C headers: never imported
    "cv2/opencv_videoio_ffmpeg*.dll",                  # video input/output only; ocr_pdf.py works on images
    "numpy/**/tests", "numpy/_core/include", "numpy/**/*.pyi",
    "symspellpy/frequency_bigramdictionary_en_*.txt",  # clean_text.py reads only frequency_dictionary_en_82_765.txt
    "lxml/includes", "lxml/**/*.pyx", "lxml/**/*.pxd", "lxml/**/*.h",
    "*.dist-info/RECORD",                              # pip's install record; the versions (METADATA) stay
]
COPY_IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "launchers", "build_app.py", "site_fix.py", "sandbox.py",
                                     "make_icon.py")
# DLLs that are part of Windows 10/11 itself. Anything else a file in the app imports must be inside the app folder.
WINDOWS_DLLS = set("""
advapi32 avicap32 avrt bcrypt bcryptprimitives cabinet cfgmgr32 comctl32 comdlg32 credui crypt32 cryptbase d2d1 d3d11 d3d9
dbghelp dnsapi dwmapi dwrite dxgi gdi32 gdiplus glu32 hid imm32 iphlpapi kernel32 kernelbase ksuser mf mfplat mfreadwrite
mpr msacm32 mscoree msi msimg32 msvcrt msvfw32 ncrypt netapi32 normaliz ntdll ntdsapi ole32 oleacc oleaut32 opengl32
powrprof propsys psapi rpcrt4 rstrtmgr secur32 setupapi shcore shell32 shlwapi sspicli ucrtbase urlmon user32 userenv
usp10 uxtheme version winhttp wininet winmm winspool.drv wintrust wldap32 ws2_32 wsock32 wtsapi32 windowscodecs dxva2 mfuuid
""".split())
VC_RUNTIME = re.compile(r"(msvcp|vcruntime|concrt|vcomp|vccorlib)\d+(_\w+)?\.dll")


def python_tag(python_dir: Path) -> str:
    """'3.13' from the embeddable Python's python313._pth."""
    for f in python_dir.glob("python3*._pth"):
        m = re.fullmatch(r"python3(\d+)\._pth", f.name)
        if m:
            return f"3.{m.group(1)}"
    raise SystemExit(f"no python3NN._pth in {python_dir}: is this the embeddable Python?")


def patch_pth(python_dir: Path) -> Path:
    """The embeddable Python's sys.path file: add Lib\\site-packages and turn on `import site` (kept isolated otherwise)."""
    pth = next(python_dir.glob("python3*._pth"))
    lines = [ln.strip() for ln in pth.read_text(encoding="utf-8").splitlines()]
    lines = [ln for ln in lines if ln and ln not in ("import site", "#import site", "Lib\\site-packages")]
    lines += ["Lib\\site-packages", "import site"]
    pth.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return pth


def prune(site: Path, patterns: list[str] = PRUNE) -> int:
    """Delete what PATTERNS match under SITE -> bytes removed."""
    removed = 0
    for pat in patterns:
        for p in sorted(site.glob(pat), key=lambda x: len(x.parts), reverse=True):
            if not p.exists():
                continue
            if p.is_dir():
                removed += sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
                shutil.rmtree(p)
            else:
                removed += p.stat().st_size
                p.unlink()
    return removed


def install_packages(site: Path, tag: str, wheels: Path | None) -> None:
    cmd = [sys.executable, "-m", "pip", "install", "--no-deps", "--only-binary=:all:", "--platform", "win_amd64",
           "--implementation", "cp", "--python-version", tag, "--target", str(site), "--no-compile",
           "-r", str(REPO / "app" / "requirements-app.txt")]
    if wheels:
        cmd += ["--no-index", "--find-links", str(wheels)]
    subprocess.run(cmd, check=True)


def pins() -> dict[str, str]:
    """{normalised name: version} from app/requirements-app.txt."""
    out = {}
    for ln in (REPO / "app" / "requirements-app.txt").read_text(encoding="utf-8").splitlines():
        ln = ln.split("#", 1)[0].strip()
        if ln:
            name, version = ln.split("==")
            out[re.sub(r"[-_.]+", "_", name.strip().lower())] = version.strip()
    return out


def copy_packages(src: Path, site: Path) -> None:
    """Copy each pinned package (the files its dist-info RECORD lists) from SRC, an existing site-packages, into SITE.
    Stops if a package is missing there or has another version: the app holds exactly the pinned ones."""
    wanted = pins()
    found = {}
    for info in src.glob("*.dist-info"):
        name, _, version = info.name[: -len(".dist-info")].rpartition("-")
        found[re.sub(r"[-_.]+", "_", name.lower())] = (version, info)
    for name, version in wanted.items():
        if name not in found or found[name][0] != version:
            have = found[name][0] if name in found else "none"
            raise SystemExit(f"{name}=={version} is needed; {src} has {have}")
        record = found[name][1] / "RECORD"
        for line in record.read_text(encoding="utf-8").splitlines():
            rel = line.rsplit(",", 2)[0].strip('"')
            if not rel or rel.startswith("..") or "__pycache__" in rel:
                continue
            f = src / rel
            if f.is_file():
                (site / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, site / rel)


NOTICES = """Podcaster: what is inside this folder, its licence, and where its source is.
The app itself: https://github.com/edenlavi1-sketch/podcaster, commit {source} (Podcaster's own code is MIT, LICENSE).
Because it includes PyMuPDF, this folder as a whole is distributed under the GNU AGPL v3 (licenses/AGPL-3.0.txt); its
complete source is that commit. More detail: THIRD-PARTY-NOTICES.md. Licence texts: LICENSE, licenses/, python/LICENSE.txt,
python/Lib/site-packages/*.dist-info/, tesseract/.

python/                 CPython embeddable {python} - PSF License - https://www.python.org/downloads/source/
python/msvcp140.dll ... Microsoft Visual C++ runtime - redistributable under its licence - https://aka.ms/vs/17/release/vc_redist.x64.exe
python/uv.exe, Podcaster.exe   this repo, app/launchers/*.cs - MIT
app/ui/qrcode.js        QR Code Generator for JavaScript, (c) 2009 Kazuhiko Arase - MIT (text in THIRD-PARTY-NOTICES.md)
tools/common_words.txt  from SymSpell's frequency dictionary, (c) 2021 Wolf Garbe, (c) 2025 mmb L - MIT (text in the file)
{packages}
tesseract/              Tesseract OCR 5.5 (UB Mannheim build) + tessdata eng, heb - Apache-2.0 - https://github.com/tesseract-ocr/tesseract
{ffmpeg} (inside imageio_ffmpeg) - GPL-3.0 (licenses/GPL-3.0.txt) - source of that version: https://ffmpeg.org/download.html
"""
LICENSES = {"pymupdf": "AGPL-3.0", "opencv_python_headless": "Apache-2.0 (OpenCV), wheel MIT", "numpy": "BSD-3-Clause",
            "symspellpy": "MIT", "python_docx": "MIT", "lxml": "BSD-3-Clause", "typing_extensions": "PSF-2.0",
            "imageio_ffmpeg": "BSD-2-Clause", "velopack": "MIT"}


def source_commit() -> str:
    """The commit this folder is built from (the AGPL's complete source): the CI's GITHUB_SHA, else the checkout's HEAD."""
    if os.environ.get("GITHUB_SHA"):
        return os.environ["GITHUB_SHA"]
    try:
        return subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown (built outside a git checkout)"


def write_notices(out: Path, python_name: str, source: str = "") -> None:
    lines = [f"python/Lib/site-packages  {n} {v} - {LICENSES.get(n, 'see its dist-info')} - https://pypi.org/project/{n}/{v}/"
             for n, v in pins().items()]
    ff = sorted(out.glob("python/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg*"))
    ffmpeg = "python/Lib/site-packages/imageio_ffmpeg/binaries/" + ff[0].name if ff else "ffmpeg"
    (out / "THIRD-PARTY-NOTICES.txt").write_text(
        NOTICES.format(python=python_name, packages="\n".join(lines), source=source or source_commit(), ffmpeg=ffmpeg),
        encoding="utf-8")


def compile_cs(source: Path, out: Path, winexe: bool = False, icon: Path | None = None) -> None:
    if not CSC.is_file():
        raise SystemExit(f"C# compiler not found: {CSC} (part of Windows' .NET Framework 4.x)")
    cmd = [str(CSC), "/nologo", "/optimize", f"/out:{out}", str(source)]
    if winexe:
        cmd.insert(2, "/target:winexe")
    if icon and icon.is_file():
        cmd.insert(2, f"/win32icon:{icon}")
    subprocess.run(cmd, check=True)


def copy_tesseract(src: Path, dst: Path, tessdata: Path | None = None, langs: tuple[str, ...] = LANGS) -> None:
    """tesseract.exe, the DLLs beside it, tessdata/configs (the `tsv` output that ocr_pdf.py asks for) and the languages."""
    if not (src / "tesseract.exe").is_file():
        raise SystemExit(f"tesseract.exe not found in {src}")
    (dst / "tessdata").mkdir(parents=True, exist_ok=True)
    shutil.copy2(src / "tesseract.exe", dst)
    for f in src.glob("*.dll"):
        shutil.copy2(f, dst)
    for sub in ("configs", "tessconfigs"):
        if (src / "tessdata" / sub).is_dir():
            shutil.copytree(src / "tessdata" / sub, dst / "tessdata" / sub, dirs_exist_ok=True)
    for lang in langs:
        found = [d / f"{lang}.traineddata" for d in (src / "tessdata", tessdata) if d and (d / f"{lang}.traineddata").is_file()]
        if not found:
            raise SystemExit(f"{lang}.traineddata not found in {src / 'tessdata'}" + (f" or {tessdata}" if tessdata else ""))
        shutil.copy2(found[0], dst / "tessdata")
    for f in src.glob("*"):
        if f.is_file() and (fnmatch.fnmatch(f.name.lower(), "*licen[cs]e*") or f.name.lower() in ("copying", "authors")):
            shutil.copy2(f, dst)


def pe_imports(path: Path) -> list[str]:
    """The DLL names a Windows .exe/.dll/.pyd imports (its import table; delay-loaded DLLs aren't listed), lower case."""
    import struct
    b = path.read_bytes()
    if b[:2] != b"MZ":
        return []
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    if b[pe:pe + 4] != b"PE\0\0":
        return []
    nsec, optsz = struct.unpack_from("<H", b, pe + 6)[0], struct.unpack_from("<H", b, pe + 20)[0]
    opt = pe + 24
    rva = struct.unpack_from("<I", b, opt + (112 if struct.unpack_from("<H", b, opt)[0] == 0x20B else 96) + 8)[0]
    secs = [struct.unpack_from("<8sIIII", b, opt + optsz + 40 * i) for i in range(nsec)]

    def off(r: int) -> int | None:
        for _, vsize, va, rsize, raw in secs:
            if va <= r < va + max(vsize, rsize):
                return r - va + raw
        return None

    out: list[str] = []
    o = off(rva) if rva else None
    while o is not None and o + 20 <= len(b):
        name_rva = struct.unpack_from("<I", b, o + 12)[0]
        if not name_rva:
            break
        n = off(name_rva)
        if n is None:
            break
        out.append(b[n:b.index(b"\0", n)].decode("ascii", "replace").lower())
        o += 20
    return out


def missing_dlls(root: Path) -> dict[str, set[Path]]:
    """DLLs imported by a file under ROOT that are neither inside ROOT nor part of Windows -> {dll: importing files}."""
    files = [f for f in root.rglob("*") if f.is_file() and f.suffix.lower() in (".exe", ".dll", ".pyd")]
    inside = {f.name.lower() for f in files}
    missing: dict[str, set[Path]] = {}
    for f in files:
        for dll in pe_imports(f):
            if dll in inside or dll.startswith(("api-ms-win-", "ext-ms-")) or dll.removesuffix(".dll") in WINDOWS_DLLS:
                continue
            missing.setdefault(dll, set()).add(f)
    return missing


def bundle_runtime(root: Path, system32: Path | None = None) -> tuple[list[str], list[str]]:
    """Copy each missing Microsoft C++ runtime DLL (msvcp140.dll...: PyMuPDF needs it, the embeddable Python doesn't ship it)
    from the build machine's System32 into the part that needs it (python or tesseract folder), next to its program, where
    Windows looks first. -> (copied, still missing: build() stops on those Windows doesn't have either)."""
    system32 = system32 or Path(os.environ.get("WINDIR", r"C:\Windows")) / "System32"
    copied: list[str] = []
    for _ in range(3):   # a copied runtime DLL may import another one
        missing = missing_dlls(root)
        todo = {d: fs for d, fs in missing.items() if VC_RUNTIME.fullmatch(d) and (system32 / d).is_file()}
        if not todo:
            break
        for dll, importers in todo.items():
            for part in {f.relative_to(root).parts[0] for f in importers}:
                dest = root / part if (root / part).is_dir() else root
                shutil.copy2(system32 / dll, dest / dll)
                copied.append(f"{dest.relative_to(root).as_posix() or '.'}/{dll}")
    still = sorted(f"{d} (needed by {', '.join(sorted(f.relative_to(root).as_posix() for f in fs)[:3])})"
                   for d, fs in missing_dlls(root).items())
    return copied, still


def folder_size(p: Path) -> int:
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())


def build(out: Path, python_zip: Path, tesseract: Path | None, wheels: Path | None, tessdata: Path | None,
          site_src: Path | None = None) -> dict:
    if out.exists():
        shutil.rmtree(out)
    py = out / "python"
    py.mkdir(parents=True)
    with zipfile.ZipFile(python_zip) as z:
        z.extractall(py)
    tag = python_tag(py)
    patch_pth(py)
    site = py / "Lib" / "site-packages"
    site.mkdir(parents=True, exist_ok=True)
    if site_src:
        copy_packages(site_src, site)
    else:
        install_packages(site, tag, wheels)
    pruned = prune(site)
    shutil.copy2(REPO / "app" / "site_fix.py", site / "sitecustomize.py")   # tools start as in a terminal (app/site_fix.py)
    compile_cs(REPO / "app" / "launchers" / "uv.cs", py / "uv.exe")
    compile_cs(REPO / "app" / "launchers" / "Podcaster.cs", out / "Podcaster.exe", winexe=True,
               icon=REPO / "app" / "launchers" / "podcaster.ico")   # app/make_icon.py makes it from app/ui/icon.svg
    if tesseract:
        copy_tesseract(tesseract, out / "tesseract", tessdata)
    else:
        print("no --tesseract: a trial build without OCR (the self-check will say so)")
    for name in ("tools", "skills", "app"):
        shutil.copytree(REPO / name, out / name, ignore=COPY_IGNORE)
    shutil.copy2(REPO / "LICENSE", out / "LICENSE")
    shutil.copy2(REPO / "THIRD-PARTY-NOTICES.md", out / "THIRD-PARTY-NOTICES.md")
    shutil.copytree(REPO / "licenses", out / "licenses", dirs_exist_ok=True)
    source = source_commit()
    write_notices(out, python_zip.name, source)
    runtime, still_missing = bundle_runtime(out)
    system32 = Path(os.environ.get("WINDIR", r"C:\Windows")) / "System32"
    absent = [s for s in still_missing if not (system32 / s.split()[0]).is_file()]
    if absent:   # not even on the build machine: the folder can't work anywhere
        raise SystemExit("DLLs missing from the app folder and from Windows:\n  " + "\n  ".join(absent))
    info = {"built": datetime.now(timezone.utc).isoformat(timespec="seconds"), "source": source,
            "version": os.environ.get("PODCASTER_VERSION", ""), "python": python_zip.name,
            "channel": os.environ.get("PODCASTER_CHANNEL", ""),   # release or beta: where this build's updates come from
            "packages": [f"{n}=={v}" for n, v in pins().items()], "tesseract": str(tesseract) if tesseract else None,
            "pruned_bytes": pruned, "runtime_dlls_added": runtime,
            # found in the build machine's System32 but not on the list of Windows' own DLLs: check them on a clean PC
            "dlls_assumed_from_windows": [s for s in still_missing if s not in absent],
            "sizes_mb": {p.name: round(folder_size(p) / 2**20, 1) for p in sorted(out.iterdir()) if p.is_dir()}}
    info["total_mb"] = round(folder_size(out) / 2**20, 1)
    (out / "build-info.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    return info


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--python-zip", type=Path, required=True, help="python-3.13.N-embed-amd64.zip from python.org")
    ap.add_argument("--tesseract", type=Path, help="an installed Tesseract folder (has tesseract.exe)")
    ap.add_argument("--wheels", type=Path, help="install from these wheel files only")
    ap.add_argument("--site-packages", type=Path, help="copy the pinned packages from this site-packages (offline)")
    ap.add_argument("--tessdata", type=Path, help="extra folder with eng/heb .traineddata")
    a = ap.parse_args()
    info = build(a.out, a.python_zip, a.tesseract, a.wheels, a.tessdata, a.site_packages)
    print(json.dumps(info, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
