#!/usr/bin/env python3
"""Native command conformance for the Chimera multicall runtime.

Runs each implemented command through a real executable (optionally under an
emulator such as qemu-aarch64-static) and asserts observable behaviour. The
result is written as JSON so CISC and RISC runs can be compared.

Usage:
  native-command-conformance.py --bin-dir DIR --arch x86_64 [--runner CMD]
                               [--output FILE]
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PASS = "pass"
FAIL = "fail"

CASES = []


def case(name, argv, stdin=b"", rc=0, contains=(), equals=None, predicate=None, timeout=15, native_only=False):
    CASES.append(
        {
            "name": name,
            "argv": argv,
            "stdin": stdin,
            "rc": rc,
            "contains": tuple(contains),
            "equals": equals,
            "predicate": predicate,
            "timeout": timeout,
            "native_only": native_only,
        }
    )


def resolve(base: Path, raw: bytes) -> Path:
    text = raw.decode().strip()
    path = Path(text)
    return path if path.is_absolute() else base / path


def build_cases(bin_dir: Path):
    exe = lambda name: str(bin_dir / name)  # noqa: E731
    case("pwd", ["pwd"], predicate=lambda r, c: r.stdout.strip().endswith(os.fsencode(c["tmp"].name)))
    case("echo", ["echo", "hello", "world"], equals=b"hello world\n")
    case("ls", ["ls"], predicate=lambda r, c: r.stdout.decode().strip() == "only.txt")
    case("cp", ["cp", "src.txt", "dst.txt"], predicate=lambda r, c: (c["tmp"] / "dst.txt").read_text() == "payload\n")
    case("mv", ["mv", "mv-a.txt", "mv-b.txt"], predicate=lambda r, c: (c["tmp"] / "mv-b.txt").exists() and not (c["tmp"] / "mv-a.txt").exists())
    case("touch", ["touch", "made.txt"], predicate=lambda r, c: (c["tmp"] / "made.txt").is_file())
    case("mkdir", ["mkdir", "made-dir"], predicate=lambda r, c: (c["tmp"] / "made-dir").is_dir())
    case("rm", ["rm", "gone.txt"], predicate=lambda r, c: not (c["tmp"] / "gone.txt").exists())
    case("cat", ["cat", "src.txt"], equals=b"payload\n")
    case("clear", ["clear"], equals=b"\x1b[2J\x1b[H")
    case("true", ["true"], rc=0)
    case("false", ["false"], rc=1)
    case("basename", ["basename", "/a/b/c.txt"], equals=b"c.txt\n")
    case("basename-suffix", ["basename", "/a/b/c.txt", ".txt"], equals=b"c\n")
    case("dirname", ["dirname", "/a/b/c.txt"], equals=b"/a/b\n")
    case("dirname-dot", ["dirname", "c.txt"], equals=b".\n")
    case("head", ["head", "-n", "2"], stdin=b"a\nb\nc\n", equals=b"a\nb\n")
    case("tail", ["tail", "-n", "2"], stdin=b"a\nb\nc\n", equals=b"b\nc\n")
    case("wc", ["wc", "-l", "-w", "-c"], stdin=b"a b\nc\n", equals=b"2 3 6\n")
    case("nl", ["nl"], stdin=b"a\nb\n", equals=b"     1\ta\n     2\tb\n")
    case("sort", ["sort"], stdin=b"c\na\nb\n", equals=b"a\nb\nc\n")
    case("uniq", ["uniq"], stdin=b"a\na\nb\n", equals=b"a\nb\n")
    case("tee", ["tee", "tee.out"], stdin=b"x\n", predicate=lambda r, c: (c["tmp"] / "tee.out").read_text() == "x\n")
    case("tr", ["tr", "a-c", "x-z"], stdin=b"abc\n", equals=b"xyz\n")
    case("tr-delete", ["tr", "-d", "b"], stdin=b"abc\n", equals=b"ac\n")
    case("cut", ["cut", "-d", ":", "-f", "2"], stdin=b"a:b:c\n", equals=b"b\n")
    case("cut-range", ["cut", "-d", ":", "-f", "1,3"], stdin=b"a:b:c\n", equals=b"a:c\n")
    case("seq", ["seq", "3"], equals=b"1\n2\n3\n")
    case("seq-step", ["seq", "1", "2", "5"], equals=b"1\n3\n5\n")
    case("printf", ["printf", "%s-%d\\n", "x", "5"], equals=b"x-5\n")
    case("test-gt", ["test", "3", "-gt", "2"], rc=0)
    case("test-lt", ["test", "3", "-lt", "2"], rc=1)
    case("test-z", ["test", "-z", ""], rc=0)
    case("test-file", ["[", "-f", "src.txt", "]"], rc=0)
    case("printenv", ["printenv", "CHIMERA_CONFORMANCE"], predicate=lambda r, c: r.stdout == b"yes\n")
    case("env", ["env", "CHIMERA_CONFORMANCE=yes", exe("printenv"), "CHIMERA_CONFORMANCE"],
         predicate=lambda r, c: r.stdout == b"yes\n", native_only=True)
    case("env-set", ["env", "CHIMERA_ADDED=yes"],
         predicate=lambda r, c: b"CHIMERA_ADDED=yes" in r.stdout)
    case("uname", ["uname", "-s"], predicate=lambda r, c: len(r.stdout.strip()) > 0)
    case("uname-machine", ["uname", "-m"], predicate=lambda r, c: len(r.stdout.strip()) > 0)
    case("arch", ["arch"], predicate=lambda r, c: len(r.stdout.strip()) > 0)
    case("id", ["id"], contains=(b"uid=", b"gid="))
    case("tty", ["tty"], rc=1, equals=b"not a tty\n")
    case("nproc", ["nproc"], predicate=lambda r, c: r.stdout.strip().isdigit() and int(r.stdout) >= 1)
    case("sleep", ["sleep", "0.05"], predicate=lambda r, c: r.elapsed >= 0.04)
    case("ln", ["ln", "src.txt", "hard.txt"], predicate=lambda r, c: (c["tmp"] / "hard.txt").exists())
    case("ln-s", ["ln", "-s", "src.txt", "soft.txt"], predicate=lambda r, c: (c["tmp"] / "soft.txt").is_symlink())
    case("unlink", ["unlink", "unlink-me.txt"], predicate=lambda r, c: not (c["tmp"] / "unlink-me.txt").exists())
    case("rmdir", ["rmdir", "made-dir"], predicate=lambda r, c: not (c["tmp"] / "made-dir").exists())
    case("realpath", ["realpath", "."], predicate=lambda r, c: r.stdout.strip() == os.fsencode(str(c["tmp"])))
    case("readlink", ["readlink", "soft.txt"], equals=b"src.txt\n")
    case("mktemp", ["mktemp"], predicate=lambda r, c: resolve(c["tmp"], r.stdout).is_file())
    case("mktemp-d", ["mktemp", "-d"], predicate=lambda r, c: resolve(c["tmp"], r.stdout).is_dir())
    case("stat", ["stat", "src.txt"], contains=(b"File: src.txt", b"Size: 8"))
    case("sync", ["sync"], rc=0)
    case("uptime", ["uptime"], predicate=lambda r, c: r.stdout.startswith(b"up "))
    case("expr", ["expr", "2", "+", "3"], equals=b"5\n")
    case("cmp-equal", ["cmp", "src.txt", "src.txt"], rc=0)
    case("cmp-different", ["cmp", "src.txt", "different.txt"], rc=1, contains=(b"cmp: files differ",))
    case("fold-width", ["fold", "-w", "4"], stdin=b"abcdefghij\n", equals=b"abcd\nefgh\nij\n")
    case("which-shell", ["which", "sh"], predicate=lambda r, c: r.stdout.strip().startswith(b"/"))


class Result:
    def __init__(self, stdout: bytes, stderr: bytes, rc: int, elapsed: float):
        self.stdout = stdout
        self.stderr = stderr
        self.rc = rc
        self.elapsed = elapsed


def prepare(tmp: Path):
    (tmp / "src.txt").write_text("payload\n")
    (tmp / "different.txt").write_text("not-the-same\n")
    (tmp / "gone.txt").write_text("bye\n")
    (tmp / "unlink-me.txt").write_text("bye\n")
    (tmp / "mv-a.txt").write_text("move\n")
    only = tmp / "ls-dir"
    only.mkdir()
    (only / "only.txt").write_text("x\n")
    return only


def run_case(case_def, bin_dir, runner, cwd, env):
    argv = [str(bin_dir / case_def["argv"][0])] + case_def["argv"][1:]
    if runner:
        argv = [runner] + argv
    start = time.time()
    proc = subprocess.run(
        argv,
        input=case_def["stdin"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=str(cwd),
        env=env,
        timeout=case_def["timeout"],
    )
    return Result(proc.stdout, proc.stderr, proc.returncode, time.time() - start)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bin-dir", type=Path, required=True)
    parser.add_argument("--arch", required=True)
    parser.add_argument("--runner", default="")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    bin_dir = args.bin_dir.resolve()
    runner = args.runner or None

    env = dict(os.environ)
    env["CHIMERA_CONFORMANCE"] = "yes"
    env["USER"] = env.get("USER", "chimera")
    env["LOGNAME"] = env.get("LOGNAME", "chimera")
    env["PATH"] = str(bin_dir) + os.pathsep + env.get("PATH", "")

    build_cases(bin_dir)

    tmp = Path(tempfile.mkdtemp(prefix="chm-conf-")).resolve()
    ls_dir = prepare(tmp)

    results = []
    try:
        for case_def in CASES:
            if case_def["native_only"] and runner:
                results.append(
                    {"name": case_def["name"], "status": "skipped", "reason": "native-only under emulation"}
                )
                continue
            cwd = ls_dir if case_def["name"] == "ls" else tmp
            work = dict(os.environ)
            work.update(env)
            try:
                result = run_case(case_def, bin_dir, runner, cwd, work)
            except subprocess.TimeoutExpired:
                results.append({"name": case_def["name"], "status": FAIL, "reason": "timeout"})
                continue
            except OSError as exc:
                results.append({"name": case_def["name"], "status": FAIL, "reason": f"exec: {exc}"})
                continue

            context = {"tmp": tmp}
            ok = result.rc == case_def["rc"]
            reason = "" if ok else f"rc {result.rc} != {case_def['rc']}"

            if ok and case_def["equals"] is not None:
                ok = result.stdout == case_def["equals"]
                if not ok:
                    reason = f"stdout {result.stdout!r} != {case_def['equals']!r}"
            if ok:
                for needle in case_def["contains"]:
                    if needle not in result.stdout:
                        ok = False
                        reason = f"stdout missing {needle!r}"
                        break
            if ok and case_def["predicate"] is not None:
                ok = bool(case_def["predicate"](result, context))
                if not ok:
                    reason = f"predicate failed (stdout={result.stdout!r} stderr={result.stderr!r})"

            entry = {
                "name": case_def["name"],
                "status": PASS if ok else FAIL,
                "rc": result.rc,
                "stdout": result.stdout.decode("utf-8", "replace")[:200],
            }
            if not ok:
                entry["reason"] = reason
                entry["stderr"] = result.stderr.decode("utf-8", "replace")[:400]
            results.append(entry)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    passed = sum(1 for r in results if r["status"] == PASS)
    skipped = sum(1 for r in results if r["status"] == "skipped")
    failed = sum(1 for r in results if r["status"] == FAIL)
    summary = {
        "schema": "CHM-NATIVE-COMMAND-CONFORMANCE-1",
        "architecture": args.arch,
        "runner": runner or "native",
        "binary": str(bin_dir / "chimera-cmd"),
        "commands": sorted({r["name"].split("-")[0] for r in results}),
        "total": len(results),
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "results": results,
    }

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")

    print(f"[conformance] arch={args.arch} runner={summary['runner']} "
          f"passed={passed}/{len(results)} skipped={skipped}")
    for r in results:
        if r["status"] == FAIL:
            print(f"  FAIL {r['name']}: {r.get('reason', '')}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
