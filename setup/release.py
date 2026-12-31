"""Build a portable Windows or Linux x64 release using only explicitly selected files."""
import hashlib
import tarfile
import io
from importlib.metadata import distributions
from pathlib import Path
import platform
import subprocess
import sys
import tomllib
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf8"))["project"]["version"]
LINUX = sys.platform == "linux"
PLATFORM = "linux" if LINUX else "windows"
EXE = "osuChitsu" if LINUX else "osuChitsu.exe"
BUILD = ROOT / "build" / ("portable-linux" if LINUX else "portable")
OUT = ROOT / "dist" / f"v{VERSION}"
NAME = f"osuChitsu-v{VERSION}-{PLATFORM}-x64"
ARCHIVE = OUT / (NAME + (".tar.gz" if LINUX else ".zip"))


def build():
    if sys.platform not in ("win32", "linux") or platform.machine().lower() not in ("amd64", "x86_64") or sys.maxsize <= 2**32:
        raise SystemExit("Use Windows or Linux x64 with 64-bit Python")
    BUILD.mkdir(parents=True, exist_ok=True)
    (BUILD / "VERSION").write_text(VERSION, encoding="utf8")
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile",
            "--name", "osuChitsu", "--specpath", str(BUILD), "--workpath", str(BUILD / "work"),
            "--distpath", str(BUILD / "bin"), "--noupx"]
    for source, dst in [(ROOT / "maintenance/replace.ps1", "maintenance"), (BUILD / "VERSION", "."), (ROOT / "models/llm.json", "models"),
                        (ROOT / "gscript.json", "."), *[(ROOT / "frontend/public" / f, "frontend/public")
                        for f in ("index.html", "app.js", "style.css")]]:
        if LINUX and dst == "maintenance":
            continue
        args.extend(["--add-data", f"{source}:{dst}"])
    subprocess.run([*args, "main.py"], cwd=ROOT, check=True)


def notices():
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if LINUX and not python_license.exists():
        python_license = Path(f"/usr/share/doc/python{sys.version_info.major}.{sys.version_info.minor}/copyright")
    texts = ["Python", python_license.read_text(encoding="utf8")]
    for name in ("react", "react-dom", "scheduler", "lucide-react"):
        texts.extend([name, (ROOT / "frontend/node_modules" / name / "LICENSE").read_text(encoding="utf8")])
    for dist in sorted(distributions(), key=lambda d: d.name):
        for file in dist.files or []:
            if (file.parts[0].endswith(".dist-info") and
                    file.name.lower().startswith(("license", "copying", "notice"))):
                texts.extend([f"{dist.name} {dist.version}", file.locate().read_text(encoding="utf8")])
    return "\n\n".join(texts)


def package():
    OUT.mkdir(parents=True, exist_ok=True)
    path = ARCHIVE
    files = {EXE: BUILD / "bin" / EXE,
             "START-HERE.txt": ROOT / "setup" / ("portable-linux.txt" if LINUX else "portable.txt")}
    for filename in ("LICENSE", "doc/usage.md", "doc/models.md", "doc/troubleshooting.md",
                     "doc/installation.md", "doc/development.md", "README.md", "AGENTS.md"):
        files[filename] = ROOT / filename
    licenses = notices().encode("utf8")
    if LINUX:
        with tarfile.open(path, "w:gz") as bundle:
            for name, source in files.items():
                entry = bundle.gettarinfo(str(source), NAME + "/" + name)
                entry.mode = 0o755 if name == EXE else 0o644
                entry.uid = entry.gid = 0
                entry.uname = entry.gname = ""
                with source.open("rb") as f:
                    bundle.addfile(entry, f)
            entry = tarfile.TarInfo(NAME + "/THIRD-PARTY-NOTICES.txt")
            entry.size = len(licenses)
            bundle.addfile(entry, io.BytesIO(licenses))
    else:
        with ZipFile(path, "w", compression=ZIP_DEFLATED) as bundle:
            for name, source in files.items():
                bundle.write(source, NAME + "/" + name)
            bundle.writestr(NAME + "/THIRD-PARTY-NOTICES.txt", licenses)
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    assets = [OUT / f"osuChitsu-v{VERSION}-{suffix}" for suffix in ("windows-x64.zip", "linux-x64.tar.gz")]
    notebook = OUT / "osuChitsu.ipynb"
    notebook.write_bytes((ROOT / "colab" / notebook.name).read_bytes())
    assets.append(notebook)
    (OUT / "SHA256SUMS.txt").write_text("".join(
        f"{hashlib.sha256(asset.read_bytes()).hexdigest()}  {asset.name}\n" for asset in assets if asset.is_file()
    ), encoding="ascii", newline="\n")
    print(path, checksum)


if __name__ == "__main__":
    build()
    package()
