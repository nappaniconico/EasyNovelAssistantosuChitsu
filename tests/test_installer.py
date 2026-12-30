# Offline integration test with a local repository and an empty dependency list.
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


@unittest.skipUnless(os.name == "nt" and shutil.which("git") and shutil.which("uv"),
                     "Windows, Git and uv required")
class InstallerTest(unittest.TestCase):
    def test_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "セットアップ test !"
            source = base / "source"
            (source / "frontend/public").mkdir(parents=True)
            env = dict(os.environ, UV_OFFLINE="1", UV_PYTHON_DOWNLOADS="never",
                       UV_PYTHON=sys.executable, GIT_TERMINAL_PROMPT="0")

            def git(*args):
                subprocess.run(["git", *args], cwd=source, check=True, capture_output=True)

            git("init", "-b", "main")
            (source / "pyproject.toml").write_text(
                '[project]\nname="fixture"\nversion="0.1.0"\nrequires-python=">=3.11"\n')
            subprocess.run(["uv", "lock"], cwd=source, env=env, check=True, capture_output=True)
            (source / "react_main.py").touch()
            (source / "frontend/public/app.js").touch()
            (source / "launch_react.bat").write_text("@echo ready>started.txt\n")
            git("add", ".")
            git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "fixture")
            script = Path(__file__).resolve().parents[1] / "onestep-install.bat"
            target = base / script.name
            target.write_bytes(script.read_bytes().replace(
                b"https://github.com/nappaniconico/EasyNovelAssistantosuChitsu.git",
                source.as_uri().encode()))
            repo = base / "EasyNovelAssistantosuChitsu"

            def run(*args, success=True):
                result = subprocess.run(["cmd.exe", "/d", "/c", script.name, *args],
                                        cwd=base, env=env, input=b"\n", capture_output=True, timeout=60)
                self.assertEqual(result.returncode == 0, success,
                                 (result.stdout + result.stderr).decode("utf8", "replace"))

            repo.mkdir()
            (repo / "keep.txt").write_text("keep")
            run(success=False)
            self.assertEqual((repo / "keep.txt").read_text(), "keep")
            repo.rename(base / "existing")
            run("--no-launch")
            self.assertTrue((repo / ".venv/Scripts/python.exe").exists())
            self.assertFalse((repo / "started.txt").exists())
            work = repo / "projects/work.json"
            work.parent.mkdir()
            work.write_text("{}")
            run()
            self.assertTrue((repo / "started.txt").exists())
            subprocess.run(["git", "switch", "-c", "other"], cwd=repo, check=True, capture_output=True)
            run(success=False)
            subprocess.run(["git", "switch", "main"], cwd=repo, check=True, capture_output=True)
            (repo / "react_main.py").write_text("# local")
            run(success=False)
            self.assertEqual((repo / "react_main.py").read_text(), "# local")
            self.assertEqual(work.read_text(), "{}")
