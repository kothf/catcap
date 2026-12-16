# PyInstaller spec for the macOS app and the Windows program.
# Build with: pyinstaller --noconfirm packaging/desktop/catcap.spec   (from the repository root)
import re
import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parents[1]
VERSION = re.search(r'__version__ = "([^"]+)"', (ROOT / "catcap/__init__.py").read_text()).group(1)
ICONS = ROOT / "build/icons"
APP_ID = "io.github.kothf.CatCap"

a = Analysis(
    [str(ROOT / "packaging/desktop/catcap_main.py")],
    pathex=[str(ROOT)],
    # The data folder sits next to the catcap package, as in a source checkout (see paths.source_root).
    datas=[(str(ROOT / "data/icons"), "data/icons")],
    hiddenimports=["PyQt6.QtSvg", "PyQt6.QtNetwork"],
    excludes=["Xlib", "tkinter", "PyQt6.QtQml", "PyQt6.QtQuick", "PyQt6.QtWebEngineCore", "PyQt6.QtMultimedia",
              "PyQt6.QtBluetooth", "PyQt6.QtPositioning", "PyQt6.QtSensors", "PyQt6.QtSerialPort",
              "PyQt6.Qt3DCore", "PyQt6.QtCharts", "PyQt6.QtDesigner"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CatCap",
    console=False,
    icon=str(ICONS / ("catcap.icns" if sys.platform == "darwin" else "catcap.ico")),
    version=None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="CatCap")

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="CatCap.app",
        icon=str(ICONS / "catcap.icns"),
        bundle_identifier=APP_ID,
        version=VERSION,
        info_plist={
            "CFBundleName": "CatCap",
            "CFBundleDisplayName": "CatCap",
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "LSMinimumSystemVersion": "12.0",
            "NSHighResolutionCapable": True,
            "NSHumanReadableCopyright": "MIT licence",
            "LSApplicationCategoryType": "public.app-category.graphics-design",
        },
    )
