#!/usr/bin/env python3
"""Run the code in a design document and the checks in a test plan.

    python3 docs/qa_run.py proto DESIGN.md             build a throwaway copy of the app
                                                       in .qa/proto with the design's code
    python3 docs/qa_run.py checks PLAN.md [A B ...]    run check groups on this checkout
    python3 docs/qa_run.py checks PLAN.md [B ...] --proto   run them on the prototype
    python3 docs/qa_run.py apply DESIGN.md             put the design's code in this checkout

Only problems are printed. The full output goes to .qa/checks.log.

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

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from qa_server import use_app_python

ROOT = Path(__file__).resolve().parent.parent
PROTO = ROOT / ".qa" / "proto"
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


def proto(design: Path) -> None:
    if PROTO.is_dir():
        server(PROTO, "stop")
        shutil.rmtree(PROTO)
    names = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT,
                           capture_output=True, text=True, check=True).stdout.split("\0")
    for name in filter(None, names):
        if (ROOT / name).is_file():
            (PROTO / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, PROTO / name)
    (ROOT / ".qa" / ".gitignore").write_text("*\n")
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


def main() -> None:
    args = [a for a in sys.argv[1:] if a != "--proto"]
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
