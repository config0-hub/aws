#!/usr/bin/env python3
"""Run in the engine's CodeBuild. Only git clone receives the repository token."""

from base64 import b64decode, b64encode
import json
import os
from os import environ as env
from pathlib import Path
import pwd
import stat
import subprocess
from tempfile import TemporaryDirectory

import boto3


def _clone(folder: Path, user: dict) -> str:
    name = env["AI_SET_NAME"]
    parameter = f"/config0/{env['CONFIG0_OWNER_ID']}/inputvars/{name}"
    value = boto3.client("ssm").get_parameter(Name=parameter, WithDecryption=True)["Parameter"]["Value"]
    token = b64decode(json.loads(b64decode(value))[name])
    auth = b64encode(b"x-access-token:" + token).decode()
    # No checkout with credentials. Never forward git's authentication exchange to the engine log.
    git = {"PATH": env["PATH"], "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_COUNT": "1",
           "GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader", "GIT_CONFIG_VALUE_0": "Authorization: Basic " + auth}
    result = subprocess.run(["git", "clone", "--quiet", "--no-checkout", "--single-branch", "--no-tags",
                             "--branch", env["AI_BRANCH"], "--", env["AI_REPOSITORY"], str(folder)],
                            env=git, capture_output=True, **user)
    if result.returncode:
        raise SystemExit(f"Could not clone {env['AI_BRANCH']} with repository credential set {name}")
    clean = {"PATH": env["PATH"]}
    subprocess.run(["git", "checkout", "--quiet", "--detach", "HEAD"], cwd=folder, env=clean, check=True, **user)
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=folder, env=clean, text=True, **user).strip()


def main() -> None:
    # The engine extracts secrets.enc.json beside this script and decrypts it in memory.
    # Keep the entire engine workspace private before starting any process as nobody.
    Path(__file__).resolve().parent.chmod(0o700)
    with TemporaryDirectory(dir="/tmp") as home:
        # The engine image runs as root. Keep repository code away from the parent's AWS environment.
        user = {}
        if os.geteuid() == 0:
            account = pwd.getpwnam("nobody")
            os.chown(home, account.pw_uid, account.pw_gid)
            user = {"user": account.pw_uid, "group": account.pw_gid, "extra_groups": []}
        folder = Path(home) / "repo"
        head = _clone(folder, user)
        # Flush the trusted marker before the build command can print its own.
        print(f"CONFIG0_BUILD_HEAD={head}", flush=True)
        if head != env["AI_HEAD"]:
            raise SystemExit(f"Attempt branch is at {head}, expected {env['AI_HEAD']}")
        command = subprocess.run(["bash", "-eo", "pipefail", "-c", env["AI_BUILD_COMMAND"]], cwd=folder,
                                 env={"PATH": env["PATH"], "HOME": home}, **user)
        if command.returncode:
            raise SystemExit(command.returncode)
        if env.get("AI_ARTIFACT"):
            bucket, key = env["AI_ARTIFACT"].removeprefix("s3://").split("/", 1)
            artifact = folder / key.split("/")[-1]
            with os.fdopen(os.open(artifact, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as body:
                info = os.fstat(body.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_uid != user.get("user", os.geteuid()) or info.st_nlink != 1:
                    raise SystemExit(f"{artifact.name} must be a regular file owned by the build user with one link")
                boto3.client("s3").put_object(Bucket=bucket, Key=key, Body=body)


if __name__ == "__main__":
    main()
