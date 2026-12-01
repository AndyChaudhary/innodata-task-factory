# Technical report: Innodata Task Factory

Team Nought, Track 1 (Coding Task Factory), Innodata AI Hackathon.

## 1. Goal

Build a reusable system that creates realistic software-development tasks from an existing codebase, each with requirements, a working reference solution and automated tests, and that produces evidence that the tasks are different from each other, reliable and repeatable.

## 2. Setup

| Item | Value |
|---|---|
| Codebase | pallets/click, tag 8.5.1 |
| Base commit | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` |
| Baseline | `pytest` gives 2434 passed, 24 skipped, 1 xfailed, 0 failed |
| Task type | New features only (no bug fixes) |
| Harness | Harbor 0.25.0, one Docker container per task |
| Generator model | OpenRouter free tier (`nvidia/nemotron-3-ultra-550b-a55b:free`), configurable |

The base commit is a real commit where the existing test suite passes. Every task package records it in `task.toml`, and every Docker image fetches exactly that commit.

## 3. Pipeline

```
feature idea ──► LLM writes the task ──► build patch ──► package as Harbor task ──► validate in Docker
      ▲                                                                                   │
      └──────────── error text and nearest real lines fed back (up to 5 attempts) ◄────────┘
```

**1. Features.** `generate.py seed` loads a hand-picked list of feature ideas. `generate.py propose` instead asks the model to propose new ones from a summary of click's public API (module by module, extracted with `ast`), told not to overlap with existing ideas.

**2. Task writing.** For each feature the model receives the idea, the original source of the files it should change, and a strict plain-text reply format with sections: `@@@ INSTRUCTION`, `@@@ EDIT` (with `@@ OLD` / `@@ NEW` / `@@ END` blocks), optional `@@@ NEWFILE`, and `@@@ TEST`. It must write an instruction that states the public API, behaviour, edge cases and error wording, a reference solution, and a pytest file.

**3. Patch building.** Each `OLD` block must match the original file exactly once. The edits are applied in a clean `git worktree` at the base commit, and `git diff` produces `solution.patch`. A reply with a missing section, an unmatched anchor or an empty change is rejected before any Docker work.

**4. Packaging.** The pipeline writes the Harbor task folder: `task.toml`, `instruction.md`, `environment/Dockerfile`, `solution/`, and `tests/`.

**5. Validation** (`factory/validate.py`):

1. Build the task's Docker image from the pinned commit.
2. Run the full suite on the untouched repo with the feature tests copied in, and record every test's outcome.
3. Apply the reference patch and run again, three times, to detect flaky tests.
4. Derive `fail_to_pass.json` (feature tests that pass only after the patch) and `pass_to_pass.json` (existing tests that pass before the patch).
5. Reject the task if any of these hold:
   - existing tests already fail at the base commit;
   - a feature test already passes without the patch (too weak to prove anything);
   - a feature test fails with the reference patch;
   - the patch breaks an existing test;
   - results differ between the three runs (flaky);
   - fewer than three feature tests pass after the patch.
6. Run `harbor run -a nop` (must give reward 0.0) and `harbor run -a oracle` (must give reward 1.0).
7. Write `validation/validation.json`.

**6. Feedback loop.** A rejected task is retried with the full list of validator problems, the model's previous reply, and, for an unmatched anchor, the closest real lines of the file. After 5 failed attempts the task is dropped and its history is kept in `tasks/_runs/`.

**7. Report.** `generate.py report` writes `tasks/REPORT.md`: per-task validity, attempts, feature-test count, rewards, files changed, and pairwise instruction overlap.

## 4. Task format and grading

Tasks use Harbor's standard layout with `environment_mode = "shared"`, so the tests run in the same container as the agent's changes. At verification time `test.sh` copies the feature tests into the repo and runs `grade.py`, which runs the whole suite and computes the reward:

- reward is **0.0** if any `pass_to_pass` test fails, or if there are no `fail_to_pass` tests;
- otherwise reward is the fraction of `fail_to_pass` tests that pass, so **1.0** means a complete, non-breaking implementation.

`instruction.md` is the only file the evaluated agent should read. It never contains solution code or mentions tests.

## 5. Results

Validation table as of 1 December 2026 (see `tasks/REPORT.md` for the latest):

| Task | Valid | Attempts | Feature tests | nop | oracle | Flaky |
|---|---|---|---|---|---|---|
| click-byte-size (hand-written reference) | yes | 1 | 26 | 0.0 | 1.0 | no |
| click-conflicts-with | yes | 3 | 18 | 0.0 | 1.0 | no |
| click-duration | yes | 5 | 49 | 0.0 | 1.0 | no |
| click-group-aliases | yes | 4 | 12 | 0.0 | 1.0 | no |
| click-truncate-text | yes | 2 | 13 | 0.0 | 1.0 | no |
| click-format-table | yes | 5 | 23 | 0.0 | 1.0 | no |

**Different.** The tasks add different kinds of feature (two parameter types, option validation, command routing, a text utility, a table formatter) and change different files: `types.py`, `core.py`, `utils.py`, `formatting.py`. Pairwise word overlap between instructions (Jaccard) is listed in `tasks/REPORT.md`. The most similar pair is expected to be `byte-size` and `duration`, which are both parameter types.

**Reliable.** Every accepted task passes both Harbor checks, and its patched test results were identical across three repeated runs. The validator rejects, rather than repairs, any task that does not pass.

**Repeatable.** Task folders pin the base commit. Anyone with Docker and Harbor can re-run `python factory/validate.py tasks/<task>` with no LLM key and get the same verdict. Generation itself depends on an LLM and is not deterministic, which is why validation is a separate, deterministic step.

**Pipeline behaviour.** Rejections show the validator doing its job. Examples from real runs: a solution that broke every test through an import error, tests whose expected numbers disagreed with the reference solution (`788645` vs `782645`), a patch that broke 65 existing tests because a shared base class lacked the new attribute, and a task that demanded ANSI-aware alignment the solution did not implement.

## 6. Design decisions and what we learned

- **Plain-text reply format instead of JSON.** Early runs asked the model for a JSON object containing code. A free-tier model repeatedly produced invalid escapes (`\d`, `\[`), so replies failed to parse. Moving to delimited text blocks removed that failure class completely.
- **Warnings are errors in click's test config.** A test using `"\[\]"` in a normal string became a `SyntaxError`. The prompt now requires raw strings for regexes.
- **Anchored edits plus a real `git diff`.** Asking the model to write a diff directly is fragile. Exact-match edits applied in a worktree always give a patch that applies cleanly to the base commit.
- **Feedback must contain the cause.** Listing failing test names was not enough. Including error text, the previous reply, and the nearest real lines for a missed anchor is what made retries converge.
- **Narrow feature specs.** Open-ended specs (for example a table formatter that should handle ANSI codes and wide characters) led the model to write tests for behaviour it never implemented. Specs that state what is not handled worked much better.
- **Install `less` in the image.** Click's pager tests fail without it, which would have made the baseline fail.
- **Provider-agnostic client.** The model is configured through environment variables, and the client supports Gemini, Anthropic and OpenAI-style APIs (OpenRouter, xAI, Groq, OpenAI).

## 7. Limitations and next steps

- Only one codebase (click) was used.
- The free-tier model needs several attempts per task (up to 5 here), and a feature can be rejected in one run and pass in a later one, as `format-table` did.
- Tests are checked against the reference solution only. No independent solver (a second model or a human) has attempted the tasks, so difficulty is not calibrated.
- Test strength is checked by "fails before, passes after" but not yet by mutation testing, which would measure how many deliberately broken versions of the solution the tests catch.
- Instruction and test alignment depends on the model. A reviewer should still read each `instruction.md`.
- `click-byte-size` was written by hand with AI assistance to establish the format and is included as a reference example, not as pipeline output.
