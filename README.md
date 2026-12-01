# Innodata Task Factory (Track 1: Coding Task Factory)

Team Nought, Innodata AI Hackathon.

A pipeline that turns a real open-source codebase into **validated, containerised coding tasks** in the Harbor 0.25 task format. An LLM proposes and writes each task (instruction, reference solution, tests). A validator then proves in Docker that the task is sound, and rejects it automatically if it is not.

- **Codebase:** [pallets/click](https://github.com/pallets/click), tag 8.5.1, base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Task type:** new feature (no bug fixes)
- **Harbor version:** 0.25.0
- **Full write-up:** [docs/TECHNICAL_REPORT.md](docs/TECHNICAL_REPORT.md)
- **Latest validation table:** [tasks/REPORT.md](tasks/REPORT.md)

## The tasks

| Task | Feature added to click |
|---|---|
| `click-byte-size` | `click.ByteSize` parameter type (`"1.5GiB"` to bytes). Hand-written reference example. |
| `click-duration` | `click.DurationParamType` / `click.DURATION` (`"1h30m"` to seconds) |
| `click-conflicts-with` | `conflicts_with` for options, so conflicting options fail with a usage error |
| `click-group-aliases` | `Group.add_alias(alias, command_name)` for command aliases |
| `click-truncate-text` | `click.truncate_text(text, width, placeholder)` |
| `click-format-table` | `click.format_table(rows, headers=None, padding=2)` plain-text table formatter |

Every task passes Harbor's two checks: `nop` (nothing changed) gives reward 0.0 and `oracle` (reference solution applied) gives reward 1.0. Each was also run three times to check that the results are stable.

## Requirements

- Linux, macOS, or Windows with WSL2
- Docker (running)
- Python 3.10 or newer (tested with 3.12 and 3.14)
- `pip install "harbor==0.25.*"`

## Re-check the committed tasks (no LLM key needed)

```bash
git clone https://github.com/AndyChaudhary/innodata-task-factory.git
cd innodata-task-factory
python3 -m venv .venv && source .venv/bin/activate
pip install "harbor==0.25.*"

python factory/validate.py tasks/click-duration
```

This builds the task's Docker image, runs click's test suite with and without the reference patch, rewrites `tests/fail_to_pass.json`, `tests/pass_to_pass.json` and `validation/validation.json`, then runs `harbor run` with the `nop` and `oracle` agents. It prints a JSON summary ending in `"valid": true`. Run it from the repository root.

You can also run Harbor directly:

```bash
harbor run -p tasks/click-duration -a nop    -k 1 -o out --no-delete -y   # expect reward 0.0
harbor run -p tasks/click-duration -a oracle -k 1 -o out --no-delete -y   # expect reward 1.0
```

## Generate new tasks (needs an LLM key)

```bash
git clone https://github.com/pallets/click click
git -C click checkout cf19179e8e2fd54c601378cec9e0d21bb12b6fb1

export LLM_API_KEY="..."            # keep it out of git
export LLM_PROVIDER=openrouter      # gemini | anthropic | openrouter | xai | groq | openai
export LLM_MODEL="vendor/model-id"  # required for OpenAI-style providers

python factory/generate.py seed                  # load the planned features
python factory/generate.py propose --n 4         # optional: let the LLM propose more
python factory/generate.py build --slug duration # build and validate one task
python factory/generate.py build --all           # build every feature that is not valid yet
python factory/generate.py report                # write tasks/REPORT.md
```

The provider and model are read from environment variables only, so nothing in the code depends on one vendor. `build` retries a failed task up to 5 times, feeding the validator's error back to the model each time.

## Repository layout

```
factory/
  generate.py      seed / propose / build / report
  validate.py      Docker validation and Harbor checks for one task
  llm.py           small LLM client (Gemini, Anthropic, OpenAI-style APIs)
  templates/       shared grader, test.sh, solve.sh and Dockerfile
tasks/
  click-<name>/    one Harbor task per folder
  REPORT.md        validation table and diversity numbers
  _features.json   the feature list
  _runs/           attempt history per task
docs/
  TECHNICAL_REPORT.md
```

### A task folder

```
click-duration/
  task.toml                  metadata, base_commit, timeouts, verifier mode
  instruction.md             the only text the evaluated agent is given
  environment/Dockerfile     click at the pinned commit, plus pytest
  solution/
    solution.patch           reference solution (a git diff)
    solve.sh                 applies the patch
  tests/
    test.sh                  copies the feature tests in and runs grade.py
    grade.py                 runs the suite and writes the reward
    feature_tests/           the new tests
    fail_to_pass.json        tests that must go from failing to passing
    pass_to_pass.json        existing tests that must keep passing
  validation/validation.json evidence from the last validation run
```

## Notes

- The generated tasks were produced with a free-tier model through OpenRouter. It is weak enough that most tasks need several attempts, and the pipeline handles that by design. See the report for the attempt counts.
- `click-byte-size` was written by hand with AI assistance as the reference example for the format. The other tasks were generated by the pipeline.
- A task that fails validation is rejected and not included in `tasks/`. The attempt history stays in `tasks/_runs/`. All six tasks currently pass.
