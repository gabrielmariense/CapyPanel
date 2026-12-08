import hashlib
import os
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import capypanel  # noqa: E402 -- after the path above, so it's this checkout's
from capypanel.ui.about import CREATOR  # noqa: E402

DIST, WORK = ROOT / "dist", ROOT / "build"
NAME = "CapyPanel"


def version_info(version: str, number: str, build: str) -> str:
    """Windows shows it in Properties > Details and SmartScreen: without it, an unnamed program."""
    parts = [int(n) for n in version.split(".")[:3]] + [int(number or 0)]
    numbers = tuple(parts + [0] * (4 - len(parts)))
    strings = {
        "CompanyName": CREATOR,
        "FileDescription": NAME,
        "FileVersion": ".".join(str(n) for n in numbers),
        "InternalName": NAME,
        "LegalCopyright": f"© {CREATOR}. GPL-3.0-only.",
        "OriginalFilename": f"{NAME}.exe",
        "ProductName": NAME,
        "ProductVersion": build,
    }
    table = ",\n        ".join(f"StringStruct({k!r}, {v!r})" for k, v in strings.items())
    return f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=0x3F, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
        {table}])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])]),
  ],
)
"""


def stamp_module(version: str, number: str, commit: str, release: bool) -> str:
    test = "" if release else f" {capypanel.TEST_WORD}"
    words = f"{version} {number} {commit}{test}"
    return f"STAMP = {words!r}\n"


def splash_x(text: str, width: int = 480) -> int:
    """The launcher takes only the line's left edge: this centres it, measured as it draws."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    # Offscreen Qt has no fonts of its own: without Windows' it measures empty boxes.
    os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ["SYSTEMROOT"]) / "Fonts"))
    from PySide6.QtGui import QFont, QFontMetrics, QGuiApplication

    _app = QGuiApplication.instance() or QGuiApplication([])
    font = QFont("Segoe UI")
    font.setPixelSize(16)
    return max(0, (width - QFontMetrics(font).horizontalAdvance(text)) // 2)


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    version, number, commit = capypanel.__version__, capypanel._NUMBER, capypanel._COMMIT
    if not (number and commit):
        print("No build number: build from a git checkout with its whole history.")
        return 1
    print(f"Building {NAME} {capypanel.BUILD}")
    WORK.mkdir(exist_ok=True)
    stamp = WORK / "stamp"
    stamp.mkdir(exist_ok=True)
    release = os.environ.get("GITHUB_REF", "").startswith(f"refs/tags/v{version}")
    module = stamp_module(version, number, commit, release)
    (stamp / f"{capypanel.STAMP}.py").write_text(module, encoding="utf-8")
    info = WORK / "version_info.txt"
    info.write_text(version_info(version, number, capypanel.BUILD), encoding="utf-8")

    # PyInstaller takes DLLs found along PATH, any program's OpenSSL too: only Windows' here.
    windows = Path(os.environ["SYSTEMROOT"])
    env = {
        **os.environ,
        "PATH": f"{windows / 'System32'}{os.pathsep}{windows}",
        "CAPYPANEL_STAMP": str(stamp),
        "CAPYPANEL_VERSION_INFO": str(info),
        "CAPYPANEL_SPLASH_TEXT": version,
        "CAPYPANEL_SPLASH_X": str(splash_x(version)),
    }
    spec = ROOT / "packaging" / "capypanel.spec"
    subprocess.run(
        [sys.executable, "-m", "PyInstaller", str(spec), "--noconfirm", "--clean",
         "--distpath", str(DIST), "--workpath", str(WORK / "pyinstaller")],
        check=True, env=env, cwd=ROOT,
    )  # fmt: skip

    exe, report = DIST / NAME / f"{NAME}.exe", WORK / "self-test.txt"
    report.unlink(missing_ok=True)
    quiet = {
        **os.environ,
        "PYINSTALLER_SUPPRESS_SPLASH_SCREEN": "1",
    }
    tested = subprocess.run(
        [str(exe), "--self-test", str(report)], timeout=300, check=False, env=quiet
    )
    print(report.read_text(encoding="utf-8") if report.exists() else "The exe wrote no report.")
    if tested.returncode != 0 or not report.exists():
        print(f"The built exe failed its self-test (exit code {tested.returncode}): no zip.")
        return 1

    archive = DIST / f"{NAME}-{version}-windows-x64.zip"
    archive.unlink(missing_ok=True)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as packed:
        for path in sorted((DIST / NAME).rglob("*")):
            if path.is_file():
                packed.write(path, Path(NAME) / path.relative_to(DIST / NAME))
    digest = sha256_of(archive)
    Path(f"{archive}.sha256").write_text(f"{digest}  {archive.name}\n", encoding="utf-8")
    print(f"{archive.name}: {archive.stat().st_size / 1e6:.1f} MB, SHA-256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
