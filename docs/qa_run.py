#!/usr/bin/env python3
"""Run the code in a design document, the checks in a test plan, or all tests at once.

    python3 docs/qa_run.py all                         run the Python tests and every plan
                                                       in docs/, side by side
    python3 docs/qa_run.py all --proto                 the same on the prototype
    python3 docs/qa_run.py proto DESIGN.md             build a throwaway copy of the app
                                                       in .qa/proto with the design's code
    python3 docs/qa_run.py checks PLAN.md [A B ...]    run check groups on this checkout
    python3 docs/qa_run.py checks PLAN.md [B ...] --proto   run them on the prototype
    python3 docs/qa_run.py apply DESIGN.md             put the design's code in this checkout

Only problems are printed. The full output of checks goes to .qa/checks.log, and that of
all to .qa/logs/. all runs each plan, and the Python tests, in a copy of its own with its
own port and .qa/, so it can run beside a test copy that is in use. It removes the copies.
It opens about 7,000 connections. macOS has 16,000 ports for them and frees each after half a
minute, so three or more runs at the same moment can fail with "can't assign address".

Design code: a fence that names a file is applied; any other fence is ignored.

    ```python file=app/new_file.py        the whole of a new file
    ```python file=app/main.py            changes to an existing file, as one or
    <<<<<<<                               more search/replace pairs; the old text
    old text                              must occur exactly once
    =======
    new text
    >>>>>>>
    ```

Checks: each "### B. Title" heading in the plan starts a group. Its ```sh fences
run together in one bash shell and print PASS/FAIL through t() from .qa/env.sh.

Whichever python3 starts it, this script and any python3 in the checks run on
the repo's .venv, found the same way as in qa_server.py.
"""
from __future__ import annotations

import fcntl
import hashlib
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from qa_server import use_app_python

ROOT = Path(__file__).resolve().parent.parent
PROTO = ROOT / ".qa" / "proto"
COPIES, LOGS = ROOT / ".qa" / "all", ROOT / ".qa" / "logs"
AT_ONCE = min(8, max(2, (os.cpu_count() or 4) // 2))  # each plan keeps about one processor core busy
NOT_TESTS = ("test_auth_flow.py", "test_helpers.py")  # changes the password of a running server; has no tests
FENCE = re.compile(r"^```(\w+)([^\n]*)\n(.*?)^```[ \t]*$", re.S | re.M)
PAIR = re.compile(r"^<<<<<<<[^\n]*\n(.*?)^=======[^\n]*\n(.*?)^>>>>>>>[^\n]*(?:\n|\Z)", re.S | re.M)


def apply_design(design: Path, target: Path) -> None:
    """Apply every file= block. Nothing is written unless all of them fit."""
    result: dict[Path, str] = {}
    problems = []
    for _, info, body in FENCE.findall(design.read_text()):
        found = re.search(r"\bfile=(\S+)", info)
        if not found:
            continue
        rel = found.group(1)
        path = (target / rel).resolve()
        if target.resolve() not in path.parents:
            problems.append(f"{rel}: outside the project")
            continue
        text = result.get(path, path.read_text() if path.is_file() else None)
        pairs = PAIR.findall(body)
        if not pairs:
            if text not in (None, body):
                problems.append(f"{rel}: already exists; use search/replace pairs")
            result[path] = body
            continue
        for old, new in pairs:
            count = (text or "").count(old) if old else 0
            if count != 1:
                first = old.strip().splitlines()[0] if old.strip() else "(empty)"
                problems.append(f"{rel}: old text found {count} times, expected 1: {first}")
            else:
                text = text.replace(old, new)
        if text is not None:
            result[path] = text
    if not result and not problems:
        problems.append("no code blocks with file= in this document")
    if problems:
        sys.exit("Nothing was applied:\n  " + "\n  ".join(problems))
    for path, text in result.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        print(f"applied  {path.relative_to(target.resolve())}")


def copy_checkout(target: Path) -> None:
    """Everything git knows or would add, so no ./data, .venv or .qa/."""
    names = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT,
                           capture_output=True, text=True, check=True).stdout.split("\0")
    for name in filter(None, names):
        if (ROOT / name).is_file():
            (target / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target / name)
    (ROOT / ".qa" / ".gitignore").write_text("*\n")


def proto(design: Path) -> None:
    if PROTO.is_dir():
        server(PROTO, "stop")
        shutil.rmtree(PROTO)
    copy_checkout(PROTO)
    apply_design(design, PROTO)
    print(f"prototype ready in {PROTO}")


def environment(root: Path) -> dict[str, str]:
    env = {**os.environ, "QA_QUIET": "1"}
    env["PATH"] = f"{Path(sys.executable).parent}{os.pathsep}{env.get('PATH', os.defpath)}"
    if root == PROTO:  # its own port, so it can run beside the normal test copy
        env["QA_PORT"] = str(int(os.environ.get("QA_PORT", "8390")) + 1)
    return env


def server(root: Path, command: str) -> None:
    done = subprocess.run([sys.executable, "docs/qa_server.py", command], cwd=root, env=environment(root),
                          capture_output=True, text=True)
    if done.returncode:
        sys.exit(done.stdout + done.stderr)


def checks(plan: Path, wanted: list[str], root: Path) -> None:
    if not (root / "docs/qa_server.py").is_file():
        sys.exit("No prototype yet. Run: python3 docs/qa_run.py proto DESIGN.md")
    groups: dict[str, str] = {}
    for section in re.split(r"^(?=#{2,3} )", plan.read_text(), flags=re.M):
        heading = re.match(r"### ([A-Z])\. ", section)
        script = "\n".join(body for lang, _, body in FENCE.findall(section) if lang == "sh")
        if heading and script:
            groups[heading.group(1)] = script
    unknown = [g for g in wanted if g not in groups]
    if unknown or not groups:
        sys.exit(f"No such check group: {' '.join(unknown)}. The plan has: {' '.join(groups) or 'none'}")
    server(root, "start")  # creates .qa/env.sh
    log = ROOT / ".qa" / "checks.log"
    log.write_text("")
    bad = False
    for name in wanted or groups:
        try:
            done = subprocess.run(["bash", "-c", groups[name]], cwd=root, env=environment(root), text=True,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
            out = done.stdout
        except subprocess.TimeoutExpired as e:
            out = (e.stdout or b"").decode(errors="replace") + "\nFAIL group stopped after 10 minutes"
        with open(log, "a") as f:
            f.write(f"== {name}\n{out}\n")
        lines = [l for l in out.splitlines() if l.strip()]
        passed = sum(l.startswith("PASS ") for l in lines)
        failed = [l for l in lines if l.startswith("FAIL ")]
        other = [l for l in lines if not l.startswith(("PASS ", "FAIL ", "Running "))]
        print(f"{name}: {passed} passed, {len(failed)} failed" + ("" if passed or failed else " - NO CHECKS RAN"))
        for line in failed + other[:20]:
            print("  " + line[:300])
        if len(other) > 20:
            print(f"  ... {len(other) - 20} more lines in .qa/checks.log")
        bad = bad or bool(failed) or not passed
    if root == PROTO:
        server(root, "stop")
    sys.exit(1 if bad else 0)


# ---------- everything at once ----------
def free_ports(count: int) -> list[int]:
    """Free ports that differ between checkouts, below those the system gives to connections."""
    port, found = 10000 + int(hashlib.sha1(str(ROOT).encode()).hexdigest(), 16) % 2000 * 10, []
    while len(found) < count:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)):
                found.append(port)
        port += 1
    return found


def remove_copy(copy: Path) -> None:
    if (copy / ".qa").is_dir():
        subprocess.run([sys.executable, "docs/qa_server.py", "stop"], cwd=copy, capture_output=True)
    shutil.rmtree(copy, ignore_errors=True)


def plan_result(out: str, code: int) -> tuple[int, str, list[str]]:
    """Checks passed, a summary and the lines to show, from the output of `checks`."""
    groups = [(int(p), int(f)) for p, f in re.findall(r"^[A-Z]: (\d+) passed, (\d+) failed", out, re.M)]
    passed, failed = (sum(n) for n in zip(*groups)) if groups else (0, 0)
    # A group without problems is one line. Problems are indented below the line of their group.
    show = [l for l in out.splitlines() if not re.fullmatch(r"[A-Z]: [1-9]\d* passed, 0 failed", l)]
    return passed, f"{passed} passed, {failed} failed" + ("" if groups else ", stopped early"), show


def python_result(out: str, code: int) -> tuple[int, str, list[str]]:
    ran = re.search(r"^Ran (\d+) tests?", out, re.M)
    count = int(ran.group(1)) if ran else 0
    ok = code == 0 and count > 0
    show = []
    for problem in out.split("=" * 70 + "\n")[1:]:  # which test, and the error without its traceback
        lines = [l for l in problem.splitlines() if l.strip()]
        error = lines[next(i for i, l in enumerate(lines) if l.startswith("-" * 70)) + 1:]
        show += [lines[0], *[f"  {l}" for l in error if not l.startswith((" ", "Traceback"))][:1]]
    if not ok and not show:  # the tests did not even start
        show = out.splitlines()[-5:]
    return count if ok else 0, f"{count} tests, " + ("all passed" if ok else "NOT all passed"), show


def run_all(source: Path) -> None:
    """The Python tests and every plan, each in its own copy of `source`."""
    if not (source / "docs/qa_server.py").is_file():
        sys.exit("No prototype yet. Run: python3 docs/qa_run.py proto DESIGN.md")
    (ROOT / ".qa").mkdir(exist_ok=True)
    lock = open(ROOT / ".qa" / "all.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("Everything is already being tested in this checkout. Wait for that to finish.")
    for left in COPIES.glob("*"):  # from a run that was killed
        remove_copy(left)
    shutil.rmtree(LOGS, ignore_errors=True)
    LOGS.mkdir()
    tests = sorted(p.stem for p in source.glob("test_*.py") if p.name not in NOT_TESTS)
    jobs = {"python-tests": (["-W", "ignore", "-m", "unittest", *tests], python_result)}
    # The longest document first: it tends to be the longest run.
    for plan in sorted((ROOT / "docs").glob("*-test-plan.md"), key=lambda p: -p.stat().st_size):
        jobs[plan.stem.removesuffix("-test-plan")] = (["docs/qa_run.py", "checks", str(plan)], plan_result)
    ports = dict(zip(jobs, free_ports(len(jobs))))
    running: dict[str, subprocess.Popen] = {}
    stopping = False

    def run(name: str) -> tuple[bool, int, str, list[str]]:
        copy, begun = COPIES / name, time.time()
        try:
            if source == ROOT:
                copy_checkout(copy)
            else:
                shutil.copytree(source, copy, ignore=shutil.ignore_patterns(".qa", "__pycache__"))
            command, read = jobs[name]
            env = {**environment(copy), "QA_PORT": str(ports[name]), "QA_PYTHON": sys.executable,
                   "PYTHONDONTWRITEBYTECODE": "1"}
            with open(LOGS / f"{name}.txt", "w+") as out:
                if stopping:
                    return False, 0, "not run", []
                # A session of its own, so that stopping it also stops what it started.
                running[name] = subprocess.Popen([sys.executable, *command], cwd=copy, env=env, text=True,
                                                 stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
                code = running[name].wait()
                out.seek(0)
                passed, summary, show = read(out.read(), code)
            if (copy / ".qa/checks.log").is_file():
                shutil.copy2(copy / ".qa/checks.log", LOGS / f"{name}.log")
            if (copy / "data").exists():  # a test copy and the Python tests have a data folder elsewhere
                code, show = 1, [*show, "it wrote to ./data"]
            return code == 0, passed, f"{summary}, {time.time() - begun:.0f} s", show
        except Exception as e:  # noqa: BLE001 - one plan that cannot run must not hide the others
            return False, 0, f"could not run: {type(e).__name__}: {e}", []
        finally:
            remove_copy(copy)

    def stop_now(*_: object) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop_now)
    begun, bad, total = time.time(), [], 0
    pool = ThreadPoolExecutor(AT_ONCE)
    try:
        waiting = {pool.submit(run, name): name for name in jobs}
        for done in as_completed(waiting):
            name, (ok, passed, summary, show) = waiting[done], done.result()
            total += passed
            bad += [] if ok else [name]
            print(f"{'ok  ' if ok else 'FAIL'} {name}: {summary}", flush=True)
            for line in show[:60]:
                print("     " + line.replace(".qa/checks.log", f".qa/logs/{name}.log")[:300], flush=True)
            if len(show) > 60:
                print(f"     ... {len(show) - 60} more lines in .qa/logs/{name}.txt", flush=True)
    except KeyboardInterrupt:
        bad = ["stopped"]
        print("Stopping", flush=True)
    finally:
        stopping = True
        for process in list(running.values()):
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
        pool.shutdown(cancel_futures=True)  # waits until every copy is removed
        shutil.rmtree(COPIES, ignore_errors=True)
    print(f"{total} checks and tests passed in {time.time() - begun:.0f} s. "
          + (f"NOT everything passed: {', '.join(bad)}" if bad else "Everything passed."))
    sys.exit(1 if bad else 0)


def main() -> None:
    args = [a for a in sys.argv[1:] if a != "--proto"]
    if args == ["all"]:
        run_all(PROTO if "--proto" in sys.argv else ROOT)
    if len(args) < 2 or args[0] not in ("proto", "apply", "checks"):
        sys.exit(__doc__)
    document = Path(args[1]).resolve()
    if not document.is_file():
        sys.exit(f"No such file: {args[1]}")
    if args[0] == "proto":
        proto(document)
    elif args[0] == "apply":
        apply_design(document, ROOT)
    else:
        checks(document, args[2:], PROTO if "--proto" in sys.argv else ROOT)


if __name__ == "__main__":
    use_app_python()
    main()
