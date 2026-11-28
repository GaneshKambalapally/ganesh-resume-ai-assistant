"""Deploy the backend to a Hugging Face Space (Gradio SDK, used only as a free Python host).

    python scripts/deploy_hf_space.py --space YOUR_USERNAME/resume-assistant-api            # dry run: build and list the bundle
    HF_TOKEN=hf_... python scripts/deploy_hf_space.py --space YOUR_USERNAME/resume-assistant-api --push

The bundle holds only the backend code (no tests, no evaluation data, no .env, no keys) plus the two files in
deploy/hf_space/. Secrets are set in the Space's Settings, Variables and secrets, never in the bundle.
Each push replaces the Space's files with this snapshot, and Hugging Face rebuilds and restarts it.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "eval", ".pytest_cache")
FORBIDDEN_NAMES = (".env", ".google_token.json", ".qdrant_local")
SECRET_PATTERNS = [
    r"gsk_[A-Za-z0-9]{20,}",
    r"GOCSPX-[A-Za-z0-9_-]{10,}",
    r"\b[0-9]{8,10}:AA[A-Za-z0-9_-]{30,}",
    r"hf_[A-Za-z0-9]{30,}",
    r"postgres(?:ql)?://[^:@/\s]+:[^@\s]{6,}@",
]


def build_bundle(dest: Path) -> list[Path]:
    shutil.copytree(BACKEND / "app", dest / "app", ignore=IGNORE)
    shutil.copytree(BACKEND / "migrations", dest / "migrations")
    shutil.copy(BACKEND / "requirements.txt", dest / "requirements.txt")
    for name in ("README.md", "server.py"):
        shutil.copy(ROOT / "deploy" / "hf_space" / name, dest / name)
    return sorted(p for p in dest.rglob("*") if p.is_file())


def scan(files: list[Path], dest: Path) -> list[str]:
    problems = []
    for f in files:
        rel = f.relative_to(dest).as_posix()
        if any(part in FORBIDDEN_NAMES for part in f.relative_to(dest).parts):
            problems.append(f"forbidden file: {rel}")
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            problems.append(f"unexpected binary file: {rel}")
            continue
        problems += [f"secret-like text in {rel}" for pat in SECRET_PATTERNS if re.search(pat, text)]
    return problems


def run(cmd: list[str], cwd: Path, token: str = "") -> str:
    out = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    text = (out.stdout + out.stderr).replace(token, "***") if token else out.stdout + out.stderr
    if out.returncode:
        raise SystemExit(f"command failed: {' '.join(cmd[:3])} ...\n{text}")
    return text


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--space", required=True, help="OWNER/NAME of the Space, e.g. yourname/resume-assistant-api")
    ap.add_argument("--push", action="store_true", help="really push (default is a dry run)")
    args = ap.parse_args()
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", args.space):
        sys.exit("--space must look like OWNER/NAME")

    dest = Path(tempfile.mkdtemp(prefix="hf_bundle_"))
    try:
        files = build_bundle(dest)
        problems = scan(files, dest)
        total = sum(f.stat().st_size for f in files)
        print(f"Bundle: {len(files)} files, {total // 1024} KB, built in {dest}")
        for f in files:
            if len(f.relative_to(dest).parts) <= 2:
                print("  ", f.relative_to(dest).as_posix())
        if problems:
            sys.exit("Refusing to continue:\n  " + "\n  ".join(problems))
        print("Scan: no secrets, keys or private files found.")
        if not args.push:
            print("Dry run only. Add --push (and set HF_TOKEN) to deploy.")
            return

        token = os.environ.get("HF_TOKEN", "")
        if not token:
            sys.exit("Set HF_TOKEN (a Hugging Face token with Write access) in the environment first.")
        owner = args.space.split("/")[0]
        run(["git", "init", "-q", "-b", "main"], dest)
        run(["git", "add", "-A"], dest)
        run(["git", "-c", "user.name=deploy", "-c", "user.email=deploy@example.invalid", "commit", "-q", "-m", "Deploy backend"], dest)
        url = f"https://{owner}:{token}@huggingface.co/spaces/{args.space}"
        print(run(["git", "push", "--force", url, "main"], dest, token).strip() or "pushed")
        print(f"Pushed. Watch the build in the Space's Logs tab: https://huggingface.co/spaces/{args.space}")
        print(f"API address once running: https://{owner.lower()}-{args.space.split('/')[1].lower()}.hf.space")
    finally:
        shutil.rmtree(dest, ignore_errors=True)


if __name__ == "__main__":
    main()
