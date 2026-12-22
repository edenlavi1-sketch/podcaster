"""Make app/launchers/podcaster.ico from app/ui/icon.svg (and icon-small.svg for 16-24 px). Run when the icon changes.

    python app/make_icon.py

No download: Microsoft Edge (part of Windows) draws each size into a canvas in a hidden window, and this script packs the
PNGs into one .ico with the standard library. Sizes: Microsoft's minimum (16, 24, 32, 48, 256) plus 20, 40, 64.
"""
from __future__ import annotations

import base64
import os
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIZES = [16, 20, 24, 32, 40, 48, 64, 256]
SMALL = 24   # this size and below use icon-small.svg
EDGE = [Path(os.environ.get(v, "")) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
        for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]

PAGE = """<!doctype html><html><body><script>
const big = "data:image/svg+xml;base64,{big}", small = "data:image/svg+xml;base64,{small}";
const sizes = {sizes}, out = [];
function load(src) {{ return new Promise((ok) => {{ const i = new Image(); i.onload = () => ok(i); i.src = src; }}); }}
(async () => {{
  const [b, s] = await Promise.all([load(big), load(small)]);
  for (const n of sizes) {{
    const c = document.createElement("canvas"); c.width = c.height = n;
    c.getContext("2d").drawImage(n <= {small_max} ? s : b, 0, 0, n, n);
    out.push(n + ":" + c.toDataURL("image/png").split(",")[1]);
  }}
  document.body.setAttribute("data-icons", out.join(" "));
}})();
</script></body></html>"""


def render() -> dict[int, bytes]:
    edge = next((e for e in EDGE if e.is_file()), None)
    if not edge:
        raise SystemExit("Microsoft Edge not found")
    b64 = lambda f: base64.b64encode((HERE / "ui" / f).read_bytes()).decode()   # noqa: E731
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "icons.html"
        page.write_text(PAGE.format(big=b64("icon.svg"), small=b64("icon-small.svg"), sizes=SIZES, small_max=SMALL),
                        encoding="utf-8")
        dom = subprocess.run([str(edge), "--headless=new", "--disable-gpu", f"--user-data-dir={Path(tmp) / 'profile'}",
                              "--virtual-time-budget=5000", "--dump-dom", page.as_uri()],
                             capture_output=True, timeout=120).stdout.decode("utf-8", "replace")
    m = re.search(r'data-icons="([^"]+)"', dom)
    if not m:
        raise SystemExit("Edge drew no icons")
    return {int(n): base64.b64decode(png) for n, png in (x.split(":", 1) for x in m.group(1).split())}


def ico(pngs: dict[int, bytes]) -> bytes:
    """An .ico holding PNG images (Windows Vista and later read PNG entries at every size)."""
    sizes = sorted(pngs)
    head = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries, data = b"", b""
    for n in sizes:
        png = pngs[n]
        entries += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(png), offset + len(data))
        data += png
    return head + entries + data


def main() -> int:
    pngs = render()
    out = HERE / "launchers" / "podcaster.ico"
    out.write_bytes(ico(pngs))
    print(f"{out}: {', '.join(str(n) for n in sorted(pngs))} px, {out.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
