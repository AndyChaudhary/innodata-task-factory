#!/usr/bin/env python3
"""Validate one Harbor task.

Builds the task image, records test results with and without the reference
patch (3 repeats to catch flaky tests), writes fail_to_pass.json and
pass_to_pass.json, then runs Harbor's official checks:
nop must give reward 0.0 and oracle must give 1.0.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEMPLATES = ROOT / "templates"


class ValidationError(Exception):
    pass


def run(cmd, log):
    cmd = [str(c) for c in cmd]
    p = subprocess.run(cmd, text=True, capture_output=True)
    with log.open("a") as f:
        f.write(f"$ {' '.join(cmd)}\n{p.stdout}{p.stderr}\n")
    if p.returncode != 0:
        tail = (p.stdout + p.stderr)[-2000:]
        raise ValidationError(f"command failed: {' '.join(cmd[:6])}\n{tail}")
    return p.stdout + p.stderr


def docker_record(tag, task, rec, name, with_solution, log):
    mounts = ["-v", f"{task / 'tests'}:/tests", "-v", f"{rec}:/rec"]
    steps = []
    if with_solution:
        mounts += ["-v", f"{task / 'solution'}:/solution"]
        steps.append("bash /solution/solve.sh")
    steps.append("cp /tests/feature_tests/*.py /app/tests/")
    steps.append(f"python /tests/grade.py --record /rec/{name}")
    inner = " && ".join(steps) + "; rc=$?; chmod -R a+rw /rec; exit $rc"
    out = run(["docker", "run", "--rm", *mounts, tag, "bash", "-c", inner], log)
    passed = set(json.loads((rec / name).read_text()))
    failed = json.loads((rec / (name + ".failed")).read_text())
    return passed, failed, out[-1500:]


def harbor_reward(task, agent, outdir, log):
    outdir.mkdir(parents=True, exist_ok=True)
    before = set(outdir.iterdir())
    run(["harbor", "run", "-p", task, "-a", agent, "-k", "1",
         "-o", outdir, "--no-delete", "-y"], log)
    new = sorted(set(outdir.iterdir()) - before)
    if not new:
        raise ValidationError("harbor produced no output folder")
    for f in new[-1].rglob("reward.txt"):
        return float(f.read_text().strip())
    raise ValidationError(f"no reward.txt found under {new[-1]}")


def validate_task(task, repeats=3, out=Path("out"), min_feature=3):
    task = Path(task).resolve()
    out = Path(out).resolve()
    for name in ("grade.py", "test.sh"):
        shutil.copy(TEMPLATES / name, task / "tests" / name)
    (task / "tests" / "test.sh").chmod(0o755)

    feature_files = sorted(p.name for p in (task / "tests" / "feature_tests").glob("*.py"))
    if not feature_files:
        raise ValidationError("the task has no feature test files")
    feature_paths = {f"tests/{n}" for n in feature_files}

    def is_feature(nodeid):
        return nodeid.split("::")[0] in feature_paths

    vdir = task / "validation"
    vdir.mkdir(exist_ok=True)
    log = vdir / "validate.log"
    log.write_text("")
    started = time.time()

    tag = "factory-" + task.name.lower()
    run(["docker", "build", "-t", tag, task / "environment"], log)
    rec = Path(tempfile.mkdtemp(prefix="rec-"))
    try:
        base_pass, base_fail, _ = docker_record(tag, task, rec, "baseline.json", False, log)
        runs = [docker_record(tag, task, rec, f"after{i}.json", True, log)
                for i in range(repeats)]
    finally:
        shutil.rmtree(rec, ignore_errors=True)

    after_pass, after_fail, after_tail = runs[0]
    flaky = any(r[0] != after_pass for r in runs)
    f2p = sorted(n for n in after_pass if is_feature(n) and n not in base_pass)
    p2p = sorted(n for n in base_pass if not is_feature(n))
    weak = sorted(n for n in base_pass if is_feature(n))
    base_broken = sorted(n for n in base_fail if not is_feature(n))
    feat_fail = sorted(n for r in runs for n in r[1] if is_feature(n))
    regress = sorted(set(p2p) - after_pass)

    def why(failures, ids):
        return "; ".join(f"{i}: {failures.get(i, '')[-250:]}" for i in ids[:3])

    problems = []
    if base_broken:
        problems.append(f"{len(base_broken)} existing tests fail at the base commit, e.g. {base_broken[:3]}")
    if weak:
        problems.append(f"{len(weak)} feature tests already pass without the reference patch (too weak), e.g. {weak[:3]}")
    if feat_fail:
        problems.append("feature tests fail WITH the reference patch: " + why(runs[0][1], feat_fail))
    if regress:
        errs = {k: v for k, v in after_fail.items() if not is_feature(k)}
        detail = why(errs, list(errs)) if errs else after_tail[-800:]
        problems.append(f"reference patch breaks {len(regress)} existing tests, e.g. {regress[:3]}. First errors: {detail}")
    if flaky:
        problems.append("flaky: results differ between repeated runs")
    if len(f2p) < min_feature:
        problems.append(f"only {len(f2p)} feature tests pass after the patch (need at least {min_feature})")

    result = {"task": task.name, "regression_tests": len(p2p), "feature_tests": len(f2p),
              "repeats": repeats, "flaky": flaky, "problems": problems}
    if not problems:
        (task / "tests" / "pass_to_pass.json").write_text(json.dumps(p2p, indent=1))
        (task / "tests" / "fail_to_pass.json").write_text(json.dumps(f2p, indent=1))
        result["nop_reward"] = harbor_reward(task, "nop", out, log)
        result["oracle_reward"] = harbor_reward(task, "oracle", out, log)
        if result["nop_reward"] != 0.0:
            problems.append(f"nop reward {result['nop_reward']} (expected 0.0)")
        if result["oracle_reward"] != 1.0:
            problems.append(f"oracle reward {result['oracle_reward']} (expected 1.0)")
    result["valid"] = not problems
    result["seconds"] = round(time.time() - started)
    (vdir / "validation.json").write_text(json.dumps(result, indent=1))
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("task", type=Path)
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--out", type=Path, default=Path("out"))
    a = ap.parse_args()
    try:
        result = validate_task(a.task, a.repeats, a.out)
    except ValidationError as e:
        sys.exit(f"FAILED: {e}")
    print(json.dumps(result, indent=1))
    sys.exit(0 if result["valid"] else 1)


if __name__ == "__main__":
    main()
