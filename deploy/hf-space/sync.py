"""Push the TempoQ web app to a Hugging Face Docker Space.

Uploads only what the console needs (Dockerfile, deps, src/, webapp/,
examples/, verify.py) plus the Space card in deploy/hf-space/README.md.
Simulator only: no IBM credentials are read or uploaded.

    HF_TOKEN=... python deploy/hf-space/sync.py [--space tempoq]
"""
import argparse
import os
import shutil
import tempfile
from pathlib import Path

from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parents[2]
INCLUDE = ["Dockerfile", "requirements-dev.txt", "pyproject.toml", "verify.py",
           "src", "webapp", "examples"]
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", "*.egg-info")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--space", default=os.environ.get("HF_SPACE", "tempoq"),
                    help="Space name, or owner/name")
    args = ap.parse_args()

    token = os.environ["HF_TOKEN"]
    api = HfApi(token=token)
    repo_id = args.space if "/" in args.space else f"{api.whoami()['name']}/{args.space}"
    api.create_repo(repo_id, repo_type="space", space_sdk="docker", exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for name in INCLUDE:
            src = ROOT / name
            if src.is_dir():
                shutil.copytree(src, stage / name, ignore=IGNORE)
            else:
                shutil.copy2(src, stage / name)
        shutil.copy2(Path(__file__).with_name("README.md"), stage / "README.md")
        api.upload_folder(folder_path=stage, repo_id=repo_id, repo_type="space",
                          commit_message="Sync from GitHub main", delete_patterns=["*"])

    owner, name = repo_id.split("/")
    print(f"Space: https://huggingface.co/spaces/{repo_id}")
    print(f"App:   https://{owner.lower()}-{name.lower().replace('_', '-')}.hf.space")


if __name__ == "__main__":
    main()
