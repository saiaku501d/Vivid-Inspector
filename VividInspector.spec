# PyInstaller build of Vivid Inspector: pyinstaller VividInspector.spec
# Produces dist/VividInspector/ (VividInspector.exe and its _internal folder)
# with the licence files next to the executable.
import shutil
import sys
from pathlib import Path

ROOT = Path(SPECPATH)
NAME = "VividInspector"

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    datas=[(str(ROOT / "locales"), "locales")],
    # Only one Qt binding may end up in the build
    excludes=["tkinter", "PyQt5", "PyQt6", "PySide2"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=NAME,
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name=NAME, upx=False)

# Licences: the app's own, the notices for the bundled libraries and their texts
out = Path(DISTPATH) / NAME
shutil.copy2(ROOT / "LICENSE", out / "LICENSE.txt")
shutil.copy2(ROOT / "THIRD_PARTY_NOTICES.md", out / "THIRD_PARTY_NOTICES.md")
shutil.copytree(ROOT / "licenses", out / "licenses", dirs_exist_ok=True)
version = f"{sys.version_info[0]}.{sys.version_info[1]}"
for candidate in (Path(sys.base_prefix) / "LICENSE.txt",
                  Path(sys.base_prefix) / "lib" / f"python{version}" / "LICENSE.txt"):
    if candidate.exists():
        shutil.copy2(candidate, out / "licenses" / "Python-LICENSE.txt")
        break
