# PyInstaller's recipe for CapyPanel.exe, run by scripts/build_exe.py. One folder and no UPX:
# a one-file exe unpacks into Temp at every start, slower and what antivirus flags most.

import os
import sys
from pathlib import Path

import pefile
from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

import capypanel
from capypanel.core.i18n import LANGUAGES

ROOT = Path(SPECPATH).parent  # noqa: F821 -- PyInstaller gives the spec its own folder
# The folder of the one module with the version, build number and commit, built into the exe.
STAMP = Path(os.environ["CAPYPANEL_STAMP"])
VERSION_INFO = os.environ["CAPYPANEL_VERSION_INFO"]
# The splash shows before Python and Qt load. Its launcher places text by its lower-left
# corner, so build_exe.py measures the version line to centre it.
SPLASH_TEXT = os.environ["CAPYPANEL_SPLASH_TEXT"]
SPLASH_X = int(os.environ["CAPYPANEL_SPLASH_X"])
SPLASH_BASELINE = 272

# The package's data files, named by kind so a tool's cache or a stray file in the source
# folder never comes along.
KINDS = ("mo", "json", "svg", "png", "ico", "txt")
datas = collect_data_files("capypanel", includes=[f"**/*.{kind}" for kind in KINDS])
datas += collect_data_files("capypanel", includes=["**/LICENSE", "**/AUTHORS"])
# The console engine the terminal uses on Windows 10: Microsoft's signed files, as they are.
CONPTY = ROOT / "src" / "capypanel" / "vendor" / "conpty"
datas += [
    (str(CONPTY / name), "capypanel/vendor/conpty")
    for name in ("conpty.dll", "OpenConsole.exe", "NOTICE.md")
]
# About names the version of each library that came along.
datas += copy_metadata("pywin32")

analysis = Analysis(  # noqa: F821
    [str(ROOT / "packaging" / "run_capypanel.py")],
    pathex=[str(ROOT / "src"), str(STAMP)],
    datas=datas,
    # The tools are loaded by name (ui/tool_catalog.py), which PyInstaller can't follow.
    hiddenimports=[*collect_submodules("capypanel"), capypanel.STAMP],
    # pywin32's window toolkit (win32ui) would bring Microsoft's MFC library along.
    excludes=["tkinter", "unittest", "pydoc", "doctest", "win32ui", "dde"],
    noarchive=False,
)
# Qt parts CapyPanel never loads, a third of the folder (its web requests are Python's, so
# Qt's OpenSSL plugin goes too). The exe's self-test checks that what it needs is still there.
UNUSED = (
    "opengl32sw.dll", "Qt6Quick", "Qt6Qml", "Qt6VirtualKeyboard", "qtvirtualkeyboardplugin",
    "Qt6Pdf", "qpdf.dll", "qopensslbackend", "mfc140u.dll",
)  # fmt: skip
QT_WORDS = {f"qtbase_{code}.qm" for code in LANGUAGES}


def imports_of(library: str) -> set[str]:
    """The DLLs a compiled library asks Windows for, in lower case."""
    image = pefile.PE(library, fast_load=True)
    image.parse_data_directories([pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
    return {entry.dll.decode().lower() for entry in getattr(image, "DIRECTORY_ENTRY_IMPORT", [])}


# OpenSSL: only the one Python itself came with, which its _ssl and _hashlib ask for by name.
# Qt's plugin asks for one too, under another name on some PCs: that one stays out.
OPENSSL = ("libcrypto", "libssl")
pythons_own = set()
for dest, source, _kind in analysis.binaries:
    if Path(dest).name.lower() in ("_ssl.pyd", "_hashlib.pyd"):
        pythons_own |= {name for name in imports_of(source) if name.startswith(OPENSSL)}
assert pythons_own, "Python's _ssl names no OpenSSL library"


def needed(entry: tuple[str, str, str]) -> bool:
    name = Path(entry[0]).name
    if Path(entry[0]).parent.name == "translations" and name.endswith(".qm"):
        return name in QT_WORDS
    if name.lower().startswith(OPENSSL):
        return name.lower() in pythons_own
    return not name.startswith(UNUSED)


analysis.binaries = [entry for entry in analysis.binaries if needed(entry)]

# Every library comes from Python, uv.lock's packages, Windows or the bundled console engine,
# never from another program on the building PC's PATH: this stops the build if one slips in.
TRUSTED = [
    Path(p).resolve() for p in (sys.base_prefix, sys.prefix, os.environ["SYSTEMROOT"], CONPTY)
]
foreign = [
    f"{dest} <- {source}"
    for dest, source, _kind in analysis.binaries
    if not any(Path(source).resolve().is_relative_to(root) for root in TRUSTED)
]
if foreign:
    raise SystemExit("Libraries from outside Python, the packages and Windows:\n" + "\n".join(foreign))
analysis.datas = [entry for entry in analysis.datas if needed(entry)]
archive = PYZ(analysis.pure)  # noqa: F821
splash = Splash(  # noqa: F821
    str(ROOT / "src" / "capypanel" / "ui" / "branding" / "splash.png"),
    binaries=analysis.binaries,
    datas=analysis.datas,
    text_pos=(SPLASH_X, SPLASH_BASELINE),
    text_size=-16,  # pixels: the picture is drawn at 1:1
    text_font="{Segoe UI}",  # braced: the launcher's Tcl script reads a bare space as two words
    text_color="#dde3ee",
    text_default=SPLASH_TEXT,
    always_on_top=False,  # never over what someone switched to while it starts
)
exe = EXE(  # noqa: F821
    archive,
    analysis.scripts,
    splash,
    exclude_binaries=True,
    name="CapyPanel",
    icon=str(ROOT / "src" / "capypanel" / "ui" / "branding" / "capypanel.ico"),
    version=VERSION_INFO,
    console=False,
    upx=False,
)
COLLECT(  # noqa: F821
    exe,
    analysis.binaries,
    analysis.datas,
    splash.binaries,
    name="CapyPanel",
    upx=False,
)
