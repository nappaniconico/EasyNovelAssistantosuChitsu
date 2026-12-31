"""Version and fast-forward updates for source installations."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib


def git(*args):
    exe = shutil.which("git")
    if not exe:
        if os.name != "nt":
            raise RuntimeError("Git が見つかりません。Git を導入してください")
        exe = "temp_git/PortableGit/cmd/git.exe"
    result = subprocess.run([exe, *args], capture_output=True, timeout=120,
                            env=dict(os.environ, GIT_TERMINAL_PROMPT="0"),
                            encoding="utf8", errors="replace")
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "Gitの実行に失敗しました")
    return result.stdout.strip()


def version():
    if getattr(sys, "frozen", False):
        return "ポータブル版 " + (Path(__file__).resolve().parent / "VERSION").read_text(encoding="utf8").strip()
    with open("pyproject.toml", "rb") as file:
        number = tomllib.load(file)["project"]["version"]
    try:
        return f"{number} · {git('branch', '--show-current')} · {git('rev-parse', '--short', 'HEAD')}"
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        return number


def check_app():
    try:
        if not Path(".git").exists():
            return "Git管理外のため配布ページで確認してください"
        git("fetch", "--quiet")
        ahead, behind = git("rev-list", "--left-right", "--count", "HEAD...@{upstream}").split()
        return f"追跡先 {git('rev-parse', '--short', '@{upstream}')}　未取得 {behind} 件・ローカルのみ {ahead} 件"
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        return f"確認失敗　{exc}"


def update_enacchi():
    try:
        if not Path(".git").exists():
            return "Git管理外のため、配布版を手動で更新してください"
        if git("status", "--porcelain", "--untracked-files=no"):
            return "未コミットの変更があります。変更を保存してから更新してください"
        before = git("rev-parse", "HEAD")
        git("pull", "--ff-only")
        if before == git("rev-parse", "HEAD"):
            return "本体に更新はありません"
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        return f"本体更新失敗　{exc}"

    uv = shutil.which("uv")
    command = [uv, "sync", "--locked", "--no-dev"] if uv else [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"]
    try:
        subprocess.run(command, check=True, timeout=600)
    except (OSError, subprocess.SubprocessError) as exc:
        return f"本体は更新済み。依存関係の同期に失敗しました。再実行してください　{exc}"
    return f"本体を {version()} に更新しました。作品を保存し、再起動してください"
