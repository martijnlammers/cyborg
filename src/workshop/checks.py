"""Trusted local check registration and revision-bound evidence."""

import json
import os
import re
import signal
import subprocess
import time
from uuid import uuid4

from .repository import atomic, encode, file_hash, git, now, read, require, safe


def snapshot(repo):
    names = git(
        "ls-files",
        "-z",
        "--cached",
        "--others",
        "--exclude-standard",
        "--full-name",
        "--",
        ":/",
        ":(exclude,top).workshop",
    ).split("\0")
    result = {}
    for name in set(names) - {""}:
        path = repo.root / name
        if path.is_symlink():
            result[name] = "link:" + os.readlink(path)
        elif safe(path).is_file():
            result[name] = f"{path.stat().st_mode}:{file_hash(path)}"
        elif path.exists():
            require(False, f"Unsupported nested repository: {name}")
    return result


def registered(repo):
    path = repo.local / "checks.json"
    return json.loads(read(path)) if path.exists() else {}


def configure(repo, args):
    checks = registered(repo)
    if args.action == "list":
        return checks
    name = args.name
    require(re.fullmatch(r"[a-zA-Z0-9_-]+", name), "Invalid check name")
    if args.action == "add":
        require(
            name not in checks,
            "Remove the existing check explicitly before replacing it",
        )
        require(args.timeout > 0, "Timeout must be positive")
        checks[name] = {
            "argv": args.argv,
            "timeout": args.timeout,
            "expect": args.expect,
        }
    else:
        require(name in checks, "Unknown check")
        del checks[name]
    atomic(repo.local / "checks.json", encode(checks))
    return {"checks": sorted(checks)}


def suite(repo):
    checks = registered(repo)
    require(checks, "Register trusted repository checks with workshop check add")
    for config in (".workshop/ast-grep/sgconfig.yml", "sgconfig.yml", "sgconfig.yaml"):
        if safe(repo.root / config).exists():
            for action in ("test", "scan"):
                checks[f"{config}:{action}"] = {
                    "argv": ["ast-grep", action, "--config", config],
                    "timeout": 300,
                    "expect": None,
                }
    return checks


def run_check(repo, config, log):
    start = time.monotonic()
    error = None
    code = None
    log.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with log.open("xb") as output:
        try:
            proc = subprocess.Popen(
                config["argv"],
                cwd=repo.root,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
                start_new_session=os.name != "nt",
            )
            try:
                code = proc.wait(timeout=config["timeout"])
            except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
                if os.name == "nt":
                    proc.kill()
                else:
                    os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
                if isinstance(exc, KeyboardInterrupt):
                    raise
                error = "timeout"
        except OSError as exc:
            error = str(exc)
    text = log.read_text(encoding="utf-8", errors="replace")
    if not error and config["expect"] and config["expect"] not in text:
        error = "required output not found"
    if re.search(
        r"(?im)^\s*(?:no tests (?:ran|found|collected)|running 0 tests|"
        r"collected 0 items|0 tests run|ran 0 tests|0 passed; 0 failed)",
        text,
    ):
        error = "empty test suite"
    return {
        "exit": code,
        "error": error,
        "passed": code == 0 and not error,
        "duration_ms": round((time.monotonic() - start) * 1000),
        "output_digest": file_hash(log),
    }


def run(repo, checks, revision):
    from .dark import revalidate

    run_id = uuid4().hex
    directory = safe(repo.local / "runs" / run_id)
    results = {}
    started = now()
    for index, (name, config) in enumerate(sorted(checks.items())):
        revalidate(repo)
        results[name] = run_check(repo, config, directory / f"{index}.log")
    atomic(directory / "checks.json", encode(checks))
    return {
        "id": run_id,
        "started": started,
        "revision": revision,
        "checks": results,
        "passed": all(r["passed"] for r in results.values()),
    }
