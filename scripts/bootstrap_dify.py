#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_VENDOR_DIR = ROOT / ".vendor" / "dify"


def latest_dify_release() -> str:
    request = urllib.request.Request(
        "https://api.github.com/repos/langgenius/dify/releases/latest",
        headers={"Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    return payload["tag_name"]


def run(command: list[str], cwd: Path | None = None) -> None:
    subprocess.run(command, cwd=cwd, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Clone the official Dify self-hosted repo into .vendor/.")
    parser.add_argument("--vendor-dir", default=str(DEFAULT_VENDOR_DIR))
    parser.add_argument("--ref", help="Git ref to checkout. Defaults to the latest GitHub release tag.")
    parser.add_argument("--repo-url", default="https://github.com/langgenius/dify.git")
    parser.add_argument("--start", action="store_true", help="Run docker compose up -d after cloning.")
    args = parser.parse_args()

    vendor_dir = Path(args.vendor_dir)
    vendor_dir.parent.mkdir(parents=True, exist_ok=True)
    ref = args.ref or latest_dify_release()

    if vendor_dir.exists():
        if not (vendor_dir / ".git").exists():
            raise SystemExit(f"{vendor_dir} exists but is not a git repository.")
        print(f"Using existing Dify checkout at {vendor_dir}")
        run(["git", "fetch", "--tags", "--depth", "1", "origin", ref], cwd=vendor_dir)
        run(["git", "checkout", ref], cwd=vendor_dir)
    else:
        print(f"Cloning Dify {ref} into {vendor_dir}")
        run(["git", "clone", "--depth", "1", "--branch", ref, args.repo_url, str(vendor_dir)])

    docker_dir = vendor_dir / "docker"
    env_example = docker_dir / ".env.example"
    env_file = docker_dir / ".env"
    if env_example.exists() and not env_file.exists():
        shutil.copy2(env_example, env_file)
        print(f"Created {env_file}")

    if args.start:
        if shutil.which("docker") is None:
            raise SystemExit("Docker is not installed or not on PATH.")
        run(["docker", "compose", "up", "-d"], cwd=docker_dir)

    print("Dify bootstrap complete.")
    print(f"Official checkout: {vendor_dir}")
    print(f"Docker env file: {env_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

