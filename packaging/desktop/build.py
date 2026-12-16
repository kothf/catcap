"""Build the macOS or Windows release of CatCap into dist/.

    python packaging/desktop/build.py

macOS:   dist/CatCap-<ver>-macos-<arch>.dmg   (CatCap.app with an Applications shortcut)
Windows: dist/CatCap-<ver>-windows-x64-setup.exe (Inno Setup, needs iscc on PATH)
         dist/CatCap-<ver>-windows-x64.zip       (portable folder)

Needs: pip install pyinstaller PyQt6 Pillow
"""

import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "packaging/desktop"
DIST = ROOT / "dist"
VERSION = re.search(r'__version__ = "([^"]+)"', (ROOT / "catcap/__init__.py").read_text()).group(1)


def run(*cmd, **kw):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def pyinstaller():
    run(sys.executable, HERE / "make_icons.py")
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--distpath", DIST / "pyinstaller", "--workpath", ROOT / "build/pyinstaller", HERE / "catcap.spec",
        cwd=ROOT)


def build_macos():
    arch = {"arm64": "arm64", "x86_64": "x86_64"}.get(platform.machine(), platform.machine())
    app = DIST / "pyinstaller/CatCap.app"
    dmg = DIST / f"CatCap-{VERSION}-macos-{arch}.dmg"
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / "CatCap"
        stage.mkdir()
        run("ditto", app, stage / "CatCap.app")
        os.symlink("/Applications", stage / "Applications")
        dmg.unlink(missing_ok=True)
        run("hdiutil", "create", "-volname", f"CatCap {VERSION}", "-srcfolder", stage, "-fs", "HFS+",
            "-format", "UDZO", "-ov", dmg)
    print(f"Built {dmg}")


def build_windows():
    folder = DIST / "pyinstaller/CatCap"
    base = DIST / f"CatCap-{VERSION}-windows-x64"
    shutil.make_archive(str(base), "zip", folder.parent, folder.name)
    print(f"Built {base}.zip")
    iscc = shutil.which("iscc") or r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
    if not Path(iscc).exists() and not shutil.which("iscc"):
        print("Inno Setup (iscc) not found: skipping the installer")
        return
    run(iscc, f"/DAppVersion={VERSION}", f"/DSourceDir={folder}", f"/DOutputDir={DIST}",
        f"/DIconFile={ROOT / 'build/icons/catcap.ico'}", f"/DLicenseFile={ROOT / 'LICENSE'}", HERE / "catcap.iss")
    print(f"Built {DIST / f'CatCap-{VERSION}-windows-x64-setup.exe'}")


def main():
    pyinstaller()
    if sys.platform == "darwin":
        build_macos()
    elif sys.platform == "win32":
        build_windows()
    else:
        print(f"Built {DIST / 'pyinstaller/CatCap'} (Linux releases ship as a .deb: packaging/build-deb.sh)")


if __name__ == "__main__":
    main()
