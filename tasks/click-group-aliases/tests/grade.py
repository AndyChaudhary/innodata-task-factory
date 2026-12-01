"""Run the repo's test suite and turn the outcome into a Harbor reward."""
import json
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
LOG_DIR = Path("/logs/verifier")


class Collector:
    def __init__(self):
        self.outcomes = {}
        self.failures = {}

    def pytest_collectreport(self, report):
        if report.failed:
            self.outcomes[report.nodeid] = "failed"
            self.failures[report.nodeid] = report.longreprtext[-600:]

    def pytest_runtest_logreport(self, report):
        if report.when == "call":
            self.outcomes[report.nodeid] = report.outcome
        elif report.outcome == "failed":
            self.outcomes[report.nodeid] = "failed"
        if report.outcome == "failed":
            self.failures[report.nodeid] = report.longreprtext[-600:]


def run_suite():
    collector = Collector()
    pytest.main(
        ["-q", "-p", "no:cacheprovider", "--continue-on-collection-errors"],
        plugins=[collector],
    )
    return collector


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--record":
        col = run_suite()
        target = Path(sys.argv[2])
        passed = sorted(n for n, o in col.outcomes.items() if o == "passed")
        failed = {n: col.failures.get(n, "") for n, o in col.outcomes.items()
                  if o == "failed"}
        target.write_text(json.dumps(passed, indent=1))
        Path(str(target) + ".failed").write_text(json.dumps(failed, indent=1))
        print(f"recorded {len(passed)} passing, {len(failed)} failing")
        return

    f2p = json.loads((TESTS_DIR / "fail_to_pass.json").read_text())
    p2p = json.loads((TESTS_DIR / "pass_to_pass.json").read_text())
    outcomes = run_suite().outcomes

    broken = [n for n in p2p if outcomes.get(n) != "passed"]
    good = [n for n in f2p if outcomes.get(n) == "passed"]
    if broken or not f2p:
        reward = 0.0
    else:
        reward = len(good) / len(f2p)

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    (LOG_DIR / "reward.txt").write_text(str(reward))
    (LOG_DIR / "grading.json").write_text(json.dumps({
        "reward": reward,
        "feature_passed": len(good), "feature_total": len(f2p),
        "regressions": broken[:50],
    }, indent=1))
    print(f"reward={reward} feature={len(good)}/{len(f2p)} regressions={len(broken)}")


if __name__ == "__main__":
    main()
