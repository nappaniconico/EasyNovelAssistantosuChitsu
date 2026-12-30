"""Build a portable Windows x64 release using only explicitly selected files."""
import hashlib
from importlib.metadata import distributions
from pathlib import Path
import platform
import subprocess
import sys
import tomllib
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf8"))["project"]["version"]
BUILD = ROOT / "build" / "portable"
OUT = ROOT / "dist" / f"v{VERSION}"
NAME = f"osuChitsu-v{VERSION}-windows-x64"


def build():
    if sys.platform != "win32" or platform.machine() != "AMD64" or sys.maxsize <= 2**32:
        raise SystemExit("Use Windows x64 with 64-bit Python")
    BUILD.mkdir(parents=True, exist_ok=True)
    (BUILD / "VERSION").write_text(VERSION, encoding="utf8")
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile",
            "--name", "osuChitsu", "--specpath", str(BUILD), "--workpath", str(BUILD / "work"),
            "--distpath", str(BUILD / "bin"), "--noupx"]
    for source, dst in [(ROOT / "maintenance/replace.ps1", "maintenance"), (BUILD / "VERSION", "."), (ROOT / "models/llm.json", "models"),
                        (ROOT / "gscript.json", "."), *[(ROOT / "frontend/public" / f, "frontend/public")
                        for f in ("index.html", "app.js", "style.css")]]:
        args.extend(["--add-data", f"{source}:{dst}"])
    subprocess.run([*args, "main.py"], cwd=ROOT, check=True)


def notices():
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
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
    path = OUT / (NAME + ".zip")
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as bundle:
        bundle.write(BUILD / "bin/osuChitsu.exe", NAME + "/osuChitsu.exe")
        for filename in ("LICENSE", "doc/usage.md", "doc/models.md", "doc/troubleshooting.md", "doc/installation.md", "doc/development.md", "README.md", "AGENTS.md"):
            bundle.write(ROOT / filename, NAME + "/" + filename)
        bundle.write(ROOT / "setup/portable.txt", NAME + "/START-HERE.txt")
        bundle.writestr(NAME + "/THIRD-PARTY-NOTICES.txt", notices())
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    (OUT / "SHA256SUMS.txt").write_text(f"{checksum}  {path.name}\n", encoding="ascii")
    print(path, checksum)


if __name__ == "__main__":
    build()
    package()
