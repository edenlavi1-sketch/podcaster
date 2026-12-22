"""Try a built app folder on a clean Windows: a Windows Sandbox (design-ui.md phase 2: "a PC without Python, uv or Tesseract").

    python app/sandbox.py --app dist/Podcaster [--out DIR]
        -> DIR/Podcaster-sandbox.wsb (double-click it) and DIR/install-in-sandbox.ps1

Windows Sandbox is a throwaway Windows 11 inside this PC: nothing done in it stays, and it has no Python, uv or Tesseract.
The .wsb file maps the app folder into it read-only and runs install-in-sandbox.ps1 at sign-in, which does what the installer
will do (until Velopack, phase 3): copies the folder to %LOCALAPPDATA%\\Podcaster\\current, adds a desktop shortcut and starts it.

Turn Windows Sandbox on once (Windows 11 Pro; an administrator PowerShell, then restart):
    Enable-WindowsOptionalFeature -Online -FeatureName Containers-DisposableClientVM -All
"""
from __future__ import annotations

import argparse
from pathlib import Path
from xml.sax.saxutils import escape

INSTALL = r"""# Runs inside Windows Sandbox at sign-in: install the mapped Podcaster folder for this user, as the installer will.
$ErrorActionPreference = "Stop"
$src = "C:\Users\WDAGUtilityAccount\Desktop\Podcaster-build"
$dst = "$env:LOCALAPPDATA\Podcaster\current"
New-Item -ItemType Directory -Force $dst | Out-Null
Copy-Item -Recurse -Force "$src\*" $dst
$shell = New-Object -ComObject WScript.Shell
$lnk = $shell.CreateShortcut("$env:USERPROFILE\Desktop\Podcaster.lnk")
$lnk.TargetPath = "$dst\Podcaster.exe"; $lnk.WorkingDirectory = $dst; $lnk.IconLocation = "$dst\Podcaster.exe,0"; $lnk.Save()
Start-Process "$dst\Podcaster.exe"
"""

WSB = """<Configuration>
  <MappedFolders>
    <MappedFolder>
      <HostFolder>{app}</HostFolder>
      <SandboxFolder>C:\\Users\\WDAGUtilityAccount\\Desktop\\Podcaster-build</SandboxFolder>
      <ReadOnly>true</ReadOnly>
    </MappedFolder>
    <MappedFolder>
      <HostFolder>{scripts}</HostFolder>
      <SandboxFolder>C:\\Users\\WDAGUtilityAccount\\Desktop\\sandbox-scripts</SandboxFolder>
      <ReadOnly>true</ReadOnly>
    </MappedFolder>
  </MappedFolders>
  <LogonCommand>
    <Command>powershell.exe -ExecutionPolicy Bypass -File C:\\Users\\WDAGUtilityAccount\\Desktop\\sandbox-scripts\\install-in-sandbox.ps1</Command>
  </LogonCommand>
  <Networking>Enable</Networking>
  <ClipboardRedirection>Enable</ClipboardRedirection>
  <MemoryInMB>4096</MemoryInMB>
</Configuration>
"""


def write(app: Path, out: Path) -> Path:
    app, out = app.resolve(), out.resolve()
    if not (app / "Podcaster.exe").is_file():
        raise SystemExit(f"{app} has no Podcaster.exe: build it first (app/build_app.py)")
    out.mkdir(parents=True, exist_ok=True)
    (out / "install-in-sandbox.ps1").write_text(INSTALL, encoding="utf-8-sig")
    wsb = out / "Podcaster-sandbox.wsb"
    wsb.write_text(WSB.format(app=escape(str(app)), scripts=escape(str(out))), encoding="utf-8")
    return wsb


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--app", type=Path, required=True, help="a built app folder (has Podcaster.exe)")
    ap.add_argument("--out", type=Path, help="where to write the two files (default: beside the app folder)")
    a = ap.parse_args()
    print(write(a.app, a.out or a.app.parent / "sandbox"))


if __name__ == "__main__":
    main()
