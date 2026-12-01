#!/usr/bin/env python3
"""Task factory: seed or propose features, have an LLM write each task,
validate it in Docker with Harbor, retry with feedback, and report.

  python factory/generate.py seed
  python factory/generate.py propose --n 4
  python factory/generate.py build --slug duration     (or --all)
  python factory/generate.py report
"""
import argparse
import ast
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import llm  # noqa: E402
import validate  # noqa: E402

BASE = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
HOME = ROOT.parent
SLUG_RE = re.compile(r"^[a-z][a-z0-9-]{1,30}$")

SEEDS = [
    {"slug": "duration", "title": "Duration parameter type",
     "idea": "A click.Duration ParamType that parses strings like '90s', '1h30m' or '2d' into a number of seconds.",
     "files_to_change": ["src/click/types.py", "src/click/__init__.py"]},
    {"slug": "conflicts-with", "title": "Mutually exclusive options",
     "idea": "An Option keyword conflicts_with=[names] so that passing two conflicting options fails with a clean usage error.",
     "files_to_change": ["src/click/core.py"]},
    {"slug": "group-aliases", "title": "Command aliases in groups",
     "idea": "Groups accept aliases for commands, e.g. @group.command(aliases=['ls']), resolved when invoking and listed in help.",
     "files_to_change": ["src/click/core.py", "src/click/decorators.py"]},
    {"slug": "format-table", "title": "Plain text table formatter",
     "idea": "click.format_table(rows, headers=None, padding=2) returns an aligned text table as a string.",
     "files_to_change": ["src/click/formatting.py", "src/click/__init__.py"]},
]


class BuildError(Exception):
    pass


def git(repo, *args, check=True):
    p = subprocess.run(["git", "-C", str(repo), *args], text=True, capture_output=True)
    if check and p.returncode:
        raise BuildError(f"git {' '.join(args[:3])} failed: {p.stderr[-400:]}")
    return p.stdout


def repo_summary(repo, base):
    files = [f for f in git(repo, "ls-tree", "-r", "--name-only", base, "src/click").split()
             if f.endswith(".py")]
    lines = []
    for f in sorted(files):
        try:
            tree = ast.parse(git(repo, "show", f"{base}:{f}"))
        except SyntaxError:
            continue
        names = [n.name for n in tree.body
                 if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and not n.name.startswith("_")]
        lines.append(f"{f}: {', '.join(names[:40])}")
    return "\n".join(lines), files


def read_sources(repo, base, paths):
    return {p: git(repo, "show", f"{base}:{p}")[:200000] for p in paths}


# ---------------------------------------------------------------- features
def features_path(tasks_dir):
    return tasks_dir / "_features.json"


def load_features(tasks_dir):
    p = features_path(tasks_dir)
    return json.loads(p.read_text()) if p.exists() else []


def save_features(tasks_dir, feats):
    tasks_dir.mkdir(parents=True, exist_ok=True)
    features_path(tasks_dir).write_text(json.dumps(feats, indent=1))


def cmd_seed(a):
    feats = load_features(a.tasks_dir)
    have = {f["slug"] for f in feats}
    feats += [s for s in SEEDS if s["slug"] not in have]
    save_features(a.tasks_dir, feats)
    print(f"{len(feats)} features in {features_path(a.tasks_dir)}")


PROPOSE_SYSTEM = (
    "You design benchmark tasks that test AI coding agents. Reply with ONE JSON object and nothing else.")


def cmd_propose(a):
    summary, files = repo_summary(a.repo, a.base)
    feats = load_features(a.tasks_dir)
    taken = "\n".join(f"- {f['slug']}: {f['idea']}" for f in feats) or "(none)"
    prompt = f"""Library: the Python package 'click' (pallets/click) at one fixed commit.
Public API by module:
{summary}

Features already planned (do NOT overlap with these):
{taken}

Propose {a.n} NEW feature requests for this library. Each must be:
- a genuinely new capability, not a bug fix and not something click already has,
- implementable in roughly 30-120 lines,
- testable with pytest and click.testing.CliRunner, no network, no real terminal,
- clearly different from the others, touching different parts of the library.

Reply as: {{"features": [{{"slug": "kebab-case-max-24-chars", "title": "...", "idea": "one or two sentences", "files_to_change": ["src/click/<module>.py"]}}]}}
Only use files from this list: {', '.join(files)}"""
    out = llm.json_call(PROPOSE_SYSTEM, prompt)
    have = {f["slug"] for f in feats}
    added = 0
    for f in out.get("features", []):
        ok = (SLUG_RE.match(str(f.get("slug", ""))) and f["slug"] not in have
              and f.get("idea") and f.get("files_to_change")
              and all(p in files for p in f["files_to_change"]))
        if ok:
            feats.append({k: f[k] for k in ("slug", "title", "idea", "files_to_change")})
            have.add(f["slug"])
            added += 1
    save_features(a.tasks_dir, feats)
    print(f"added {added} features; {len(feats)} total")


# ---------------------------------------------------------------- building
BUILD_SYSTEM = (
    "You are an expert Python engineer writing one benchmark task for evaluating AI coding agents. "
    "Follow the requested plain-text reply format exactly.")


FORMAT = """Reply in EXACTLY this plain-text format. It is NOT JSON: do not use code fences and do not escape anything, write code and text as it appears in the file.

@@@ INSTRUCTION
# Title
...markdown the AI agent will read...
@@@ EDIT src/click/<file>.py
@@ OLD
exact text copied from the original file (must occur exactly once there)
@@ NEW
the replacement text
@@ END
@@@ NEWFILE src/click/<file>.py
full content of a new file (optional section)
@@@ TEST
complete pytest file
@@@ END

Marker lines (@@@ ..., @@ OLD, @@ NEW, @@ END) must each be alone on a line starting at column 0. Inside one @@@ EDIT section you may repeat the @@ OLD / @@ NEW / @@ END block, and you may use several @@@ EDIT sections. The last line of the reply must be '@@@ END'."""


def build_prompt(feature, sources, previous, problems):
    src = "\n\n".join(f"=== {p} (original file) ===\n{t}" for p, t in sources.items())
    text = f"""Write a benchmark task for this feature request on the Python library 'click'.

FEATURE: {feature['title']}
IDEA: {feature['idea']}

{src}

The task has three parts:
1. INSTRUCTION: markdown, starting with a '# Title' line. The evaluated AI agent sees ONLY this text and the repository, so state precisely the public names and signatures, exact behaviour, edge cases, which exception types are raised, and any message wording the tests check. Do not mention tests. Do not include solution code.
2. EDIT / NEWFILE: the reference solution. Anchor each OLD block on one or two distinctive existing lines, copied character for character from the file shown above, so it occurs exactly once (to add code at the end of a file, anchor on its last unique lines and repeat them in NEW). CRITICAL: Copy every OLD block character-for-character from the supplied original source, preserving indentation, blank lines, and punctuation. Never reconstruct, paraphrase, or guess an anchor. Verify that each OLD block occurs exactly once in the supplied source. If unsure, choose a shorter distinctive contiguous block that is actually present. Inspect the existing implementation and nearby classes/functions before choosing public APIs, signatures, inheritance, error messages, or integration points. Follow established Click patterns; do not invent methods, constructor arguments, or behavior unsupported by the supplied source. Keep it minimal, follow click's style, keep Python 3.12 compatibility. Never touch tests/.
3. TEST: a complete pytest file with at least 8 test functions (parametrize is fine) covering normal use, edge cases and error handling. Test ONLY behaviour stated in the INSTRUCTION. Deterministic, no network, no sleeping, no real terminal (use click.testing.CliRunner). Use 'import click' at module level and touch the new feature inside the test functions, so each test fails on the original code and passes with the reference solution. The project's pytest config turns warnings into errors, so write every regex or backslash string as a raw string (r"...") or use re.escape. Base expected outputs, exception types, error messages, and formatting strictly on the instruction and existing project behavior. Do not guess exact wording, spacing, callback signatures, or API behavior. For CLI tests, verify callback signatures and invocation against Click's existing conventions. Choose simple inputs whose expected values are easy to check by hand, and double-check every expected number.

Rules: do not change existing behaviour, do not break existing tests, and the instruction must contain everything a competent engineer needs to pass the tests. Keep the feature narrow: implement ONLY what the IDEA says, and state in the INSTRUCTION what is deliberately not handled (for example no ANSI-aware or wide-character alignment, no extra options). Test only behaviour written explicitly in the INSTRUCTION; if you are unsure whether a case is specified, leave that test out. The reference solution and every test must agree with the INSTRUCTION word for word, including error message wording.

{FORMAT}"""
    if previous:
        text += ("\n\nYOUR PREVIOUS ATTEMPT WAS REJECTED.\nProblems found by the validator:\n- "
                 + "\n- ".join(problems)
                 + "\n\nDecide whether the TEST or the reference solution contradicts the INSTRUCTION and fix the wrong part; recompute every expected value step by step.\n\nYour previous reply (fix it and send the complete corrected reply in the same format):\n"
                 + previous[:30000])
    return text


def strip_fence(body):
    lines = body.split("\n")
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if len(lines) >= 2 and lines[0].startswith("```") and lines[-1].startswith("```"):
        lines = lines[1:-1]
    return "\n".join(lines)


def parse_edits(path, lines):
    edits, mode, old, new = [], None, [], []
    for line in lines:
        s = line.rstrip()
        if s == "@@ OLD":
            mode, old, new = "old", [], []
        elif s == "@@ NEW" and mode == "old":
            mode = "new"
        elif s == "@@ END" and mode == "new":
            edits.append({"path": path, "old": "\n".join(old).strip("\n"),
                          "new": "\n".join(new).strip("\n")})
            mode = None
        elif mode == "old":
            old.append(line)
        elif mode == "new":
            new.append(line)
    if mode is not None:
        raise BuildError(f"an edit block for {path} is missing its '@@ END' line")
    if not edits:
        raise BuildError(f"the EDIT section for {path} has no '@@ OLD' / '@@ NEW' / '@@ END' block")
    return edits


def parse_reply(text):
    sections, cur, ended = [], None, False
    for line in text.replace("\r\n", "\n").split("\n"):
        s = line.rstrip()
        if s.startswith("@@@ "):
            if cur:
                sections.append(cur)
            head = s[4:].strip()
            if head == "END":
                cur, ended = None, True
                break
            cur = (head, [])
        elif cur is not None:
            cur[1].append(line)
    if not ended:
        raise BuildError("the reply was cut off or is missing the final '@@@ END' line")
    sol = {"edits": [], "new_files": []}
    for head, lines in sections:
        kind, _, arg = head.partition(" ")
        body = "\n".join(lines)
        if kind == "INSTRUCTION":
            sol["instruction_md"] = strip_fence(body)
        elif kind == "TEST":
            sol["test_py"] = strip_fence(body) + "\n"
        elif kind == "NEWFILE":
            sol["new_files"].append({"path": arg.strip(), "content": strip_fence(body) + "\n"})
        elif kind == "EDIT":
            sol["edits"] += parse_edits(arg.strip(), lines)
        else:
            raise BuildError(f"unknown section '@@@ {head}'")
    return sol


def safe_path(p):
    p = str(p)
    if p.startswith("/") or ".." in Path(p).parts or not p.startswith("src/") or not p.endswith(".py"):
        raise BuildError(f"path not allowed: {p}")
    return p


def check_solution(sol):
    for key, marker in (("instruction_md", "@@@ INSTRUCTION"), ("edits", "@@@ EDIT"), ("test_py", "@@@ TEST")):
        if not sol.get(key):
            raise BuildError(f"model reply has no {marker} section")
    if not isinstance(sol["edits"], list) or not sol["edits"]:
        raise BuildError("'edits' must be a non-empty list")
    if not str(sol["instruction_md"]).strip().startswith("#"):
        raise BuildError("instruction_md must start with a '# Title' line")
    if len(re.findall(r"^\s*def test_", sol["test_py"], re.M)) < 5:
        raise BuildError("test_py needs at least 5 top-level test functions")


def make_patch(repo, base, sol):
    wt = Path(tempfile.mkdtemp(prefix="wt-"))
    git(repo, "worktree", "add", "--detach", str(wt), base)
    try:
        for e in sol["edits"]:
            path = safe_path(e["path"])
            f = wt / path
            if not f.is_file():
                raise BuildError(f"edit targets a file that does not exist: {path}")
            old, new = e["old"], e["new"]
            text = f.read_text()
            n = text.count(old) if old else 0
            if n != 1:
                hint = ""
                if n == 0:
                    import difflib
                    first = next((x for x in old.split("\n") if x.strip()), "")
                    close = difflib.get_close_matches(first, text.split("\n"), n=3, cutoff=0.4)
                    if close:
                        hint = " Closest real lines in the file: " + " | ".join(repr(c) for c in close) + "."
                raise BuildError(f"edit for {path}: 'old' text was found {n} times (must be exactly once): {old[:80]!r}.{hint} Use a SHORT anchor (one or two lines) copied character for character from the file.")
            f.write_text(text.replace(old, new, 1))
        for nf in sol.get("new_files") or []:
            path = safe_path(nf["path"])
            (wt / path).parent.mkdir(parents=True, exist_ok=True)
            (wt / path).write_text(nf["content"])
        git(wt, "add", "-A")
        patch = git(wt, "diff", "--cached", "--no-color")
    finally:
        git(repo, "worktree", "remove", "--force", str(wt), check=False)
        shutil.rmtree(wt, ignore_errors=True)
    if not patch.strip():
        raise BuildError("the reference solution changes nothing")
    return patch if patch.endswith("\n") else patch + "\n"


TASK_TOML = '''schema_version = "1.4"
artifacts = []

[task]
name = "innodata/click-{slug}"
version = "1.0.0"
description = {desc}
authors = []
keywords = ["click", "feature"]

[metadata]
author_name = "Team Nought"
author_email = "unknown"
difficulty = "medium"
category = "software_engineering"
tags = ["python", "feature"]
repository = "https://github.com/pallets/click"
base_commit = "{base}"
license = "BSD-3-Clause"
expert_time_estimate_min = 15.0
junior_time_estimate_min = 45.0

[verifier]
timeout_sec = 600.0
environment_mode = "shared"
collect = []

[verifier.env]

[agent]
timeout_sec = 900.0

[environment]
network_mode = "public"
build_timeout_sec = 900.0
os = "linux"
mcp_servers = []

[environment.env]

[solution.env]
'''


def materialize(task_dir, feature, sol, patch, base):
    if task_dir.exists():
        shutil.rmtree(task_dir)
    for d in ("environment", "solution", "tests/feature_tests"):
        (task_dir / d).mkdir(parents=True)
    slug = feature["slug"]
    (task_dir / "task.toml").write_text(TASK_TOML.format(
        slug=slug, base=base, desc=json.dumps(feature["title"])))
    (task_dir / "instruction.md").write_text(sol["instruction_md"].strip() + "\n")
    dockerfile = (validate.TEMPLATES / "Dockerfile").read_text().replace("@@BASE@@", base)
    (task_dir / "environment" / "Dockerfile").write_text(dockerfile)
    shutil.copy(validate.TEMPLATES / "solve.sh", task_dir / "solution" / "solve.sh")
    (task_dir / "solution" / "solve.sh").chmod(0o755)
    (task_dir / "solution" / "solution.patch").write_text(patch)
    (task_dir / "tests" / "feature_tests" / f"test_{slug.replace('-', '_')}.py").write_text(sol["test_py"])


def build_one(feature, a):
    slug = feature["slug"]
    task_dir = a.tasks_dir / f"click-{slug}"
    sources = read_sources(a.repo, a.base, feature["files_to_change"])
    history, previous, problems = [], None, []
    for attempt in range(1, a.attempts + 1):
        print(f"[{slug}] attempt {attempt}/{a.attempts}: asking the model ...", flush=True)
        t0, sol, result = time.time(), None, None
        try:
            raw = llm.complete(BUILD_SYSTEM, build_prompt(feature, sources, previous, problems))
            previous = raw
            sol = parse_reply(raw)
            check_solution(sol)
            patch = make_patch(a.repo, a.base, sol)
            materialize(task_dir, feature, sol, patch, a.base)
            print(f"[{slug}] validating in Docker (a few minutes) ...", flush=True)
            result = validate.validate_task(task_dir, repeats=3, out=HOME / "out")
            problems = result["problems"]
        except (BuildError, validate.ValidationError, ValueError, KeyError, TypeError) as e:
            problems = [f"{type(e).__name__}: {e}"]
        history.append({"attempt": attempt, "seconds": round(time.time() - t0),
                        "valid": bool(result and result["valid"]), "problems": problems})
        print(f"[{slug}] -> {'VALID' if history[-1]['valid'] else 'rejected: ' + '; '.join(problems)[:600]}", flush=True)
        if history[-1]["valid"]:
            break
    runs = a.tasks_dir / "_runs"
    runs.mkdir(exist_ok=True)
    (runs / f"click-{slug}.json").write_text(json.dumps(history, indent=1))
    return history[-1]["valid"]


def already_valid(a, slug):
    vf = a.tasks_dir / f"click-{slug}" / "validation" / "validation.json"
    return vf.exists() and json.loads(vf.read_text()).get("valid") is True


def cmd_build(a):
    feats = load_features(a.tasks_dir)
    if a.slug:
        feats = [f for f in feats if f["slug"] == a.slug]
        if not feats:
            sys.exit(f"unknown slug {a.slug!r}; run 'seed' first")
    elif a.all:
        feats = [f for f in feats if not already_valid(a, f["slug"])]
    else:
        sys.exit("give --slug NAME or --all")
    ok = [build_one(f, a) for f in feats]
    print(f"done: {sum(ok)} valid of {len(ok)} built")


# ---------------------------------------------------------------- report
def words(text):
    return set(re.findall(r"[a-z]{4,}", text.lower()))


def cmd_report(a):
    rows = []
    for d in sorted(a.tasks_dir.glob("click-*")):
        vf = d / "validation" / "validation.json"
        if not vf.exists():
            continue
        v = json.loads(vf.read_text())
        runs = d.parent / "_runs" / f"{d.name}.json"
        attempts = len(json.loads(runs.read_text())) if runs.exists() else 1
        patch = d / "solution" / "solution.patch"
        files = sorted(set(re.findall(r"^diff --git a/(\S+)", patch.read_text(), re.M))) if patch.exists() else []
        rows.append({"name": d.name, "valid": v.get("valid"), "attempts": attempts,
                     "feature_tests": v.get("feature_tests"), "regression_tests": v.get("regression_tests"),
                     "flaky": v.get("flaky"), "nop": v.get("nop_reward"), "oracle": v.get("oracle_reward"),
                     "files": files, "words": words((d / "instruction.md").read_text())})
    lines = ["# Validation report", "",
             "| task | valid | attempts | feature tests | nop | oracle | flaky | files changed |",
             "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['name']} | {r['valid']} | {r['attempts']} | {r['feature_tests']} | {r['nop']} | {r['oracle']} | {r['flaky']} | {', '.join(r['files'])} |")
    sims = []
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            a_, b_ = rows[i]["words"], rows[j]["words"]
            sims.append((rows[i]["name"], rows[j]["name"], round(len(a_ & b_) / max(1, len(a_ | b_)), 2)))
    lines += ["", "## Diversity: instruction word overlap (Jaccard, lower = more different)", ""]
    lines += [f"- {x} vs {y}: {s}" for x, y, s in sims] or ["- (need at least two tasks)"]
    valid = sum(1 for r in rows if r["valid"])
    lines += ["", f"**{valid} of {len(rows)} tasks passed all checks.**"]
    (a.tasks_dir / "REPORT.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, default=HOME / "click")
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--tasks-dir", type=Path, default=HOME / "tasks")
    ap.add_argument("--attempts", type=int, default=5)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("seed")
    p = sub.add_parser("propose")
    p.add_argument("--n", type=int, default=4)
    p = sub.add_parser("build")
    p.add_argument("--slug")
    p.add_argument("--all", action="store_true")
    sub.add_parser("report")
    a = ap.parse_args()
    try:
        {"seed": cmd_seed, "propose": cmd_propose, "build": cmd_build, "report": cmd_report}[a.cmd](a)
    except (llm.LLMError, BuildError) as e:
        sys.exit(f"ERROR: {e}")


if __name__ == "__main__":
    main()
