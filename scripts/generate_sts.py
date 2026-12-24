"""Write docs/STS.md from docs/STS_template.md and the recorded test results.

The results come only from the files in docs/evidence:
    pytest_results.xml     python -m pytest -v --junitxml=docs/evidence/pytest_results.xml
    browser_results.json   node tests/e2e/walkthrough.js
    other_results.json     clean installation and GitHub Actions runs
A case without a recorded result is reported as "Not Executed".
"""
import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cases import BROWSER, GROUPS, OTHER  # noqa: E402

DOCS = Path(__file__).resolve().parent.parent / "docs"
EVIDENCE = DOCS / "evidence"
PASS, FAIL, NOT_RUN = "Pass", "Fail", "Not Executed"
REQUIREMENTS = [f"FR-{n:02}" for n in range(1, 12)] + [f"NFR-{n:02}" for n in range(1, 9)]
NAMES = dict(zip(REQUIREMENTS, [
    "Task and course management", "Smart priority", "Workload analysis", "Conflict detection",
    "Study schedule", "Task dependencies", "Progress analytics", "Registration and login",
    "JWT authentication", "Streamlit dashboards", "Logout and sessions", "Usability",
    "Maintainability", "Modularity", "Reliability", "Data integrity", "Portability", "Traceability",
    "Privacy"]))


def read_pytest() -> tuple[dict, dict]:
    """Totals, and ``{(file, function): [status of each parameter set]}``."""
    suite = ET.parse(EVIDENCE / "pytest_results.xml").getroot().find("testsuite")
    results = defaultdict(list)
    for case in suite.iter("testcase"):
        bad = case.find("failure") is not None or case.find("error") is not None
        status = FAIL if bad else NOT_RUN if case.find("skipped") is not None else PASS
        results[case.get("classname").split(".")[-1], case.get("name").split("[")[0]].append(status)
    number = {k: int(suite.get(k)) for k in ("tests", "failures", "errors", "skipped")}
    number["passed"] = number["tests"] - number["failures"] - number["errors"] - number["skipped"]
    number["time"] = f"{float(suite.get('time')):.1f}"
    number["date"] = datetime.fromisoformat(suite.get("timestamp")).strftime("%d %B %Y, %H:%M UTC")
    return number, results


def load(name: str) -> dict:
    path = EVIDENCE / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def table(caption: str, widths: str, head: list[str], rows: list[list[str]]) -> str:
    lines = [f"<!-- table: {caption} | {widths} -->", "| " + " | ".join(head) + " |",
             "|" + "---|" * len(head)]
    return "\n".join(lines + ["| " + " | ".join(map(cell, row)) + " |" for row in rows])


def main() -> None:
    totals, results = read_pytest()
    browser = load("browser_results.json")
    browser_results = {r["id"]: r for r in browser.get("results", [])}
    other = load("other_results.json")
    status_of, covers, used, sections, group_rows = {}, defaultdict(list), set(), [], []

    def note(case_id: str, requirements: str, status: str) -> None:
        status_of[case_id] = status
        for r in requirements.split(", "):
            covers[r].append(case_id)

    mapping = []
    for title, module, cases in GROUPS:
        rows, checks = [], 0
        for c in cases:
            found = []
            for name in c.tests.split():
                if (module, name) not in results:
                    sys.exit(f"{c.id}: {module}.{name} is not in pytest_results.xml")
                found += results[module, name]
                used.add((module, name))
            passed = found.count(PASS)
            status = PASS if passed == len(found) else FAIL if FAIL in found else NOT_RUN
            actual = ("As expected" if status == PASS else "Different from expected") + (
                f" ({passed} of {len(found)} checks passed)" if status != PASS or len(found) > 1 else "")
            note(c.id, c.requirements, status)
            checks += len(found)
            rows.append([c.id, c.requirements, c.scenario, c.precondition, c.steps, c.data,
                         c.expected, actual, status])
            mapping.append([c.id, "<br>".join(f"`{n}`" for n in c.tests.split())])
        sections.append(f"### 13.{len(sections) + 1} {title}\n\nTest file: `tests/{module}.py`\n\n" + table(
            title, "6,8,14,12,15,15,15,9,6",
            ["ID", "Requirement", "Scenario", "Preconditions", "Steps", "Input", "Expected result",
             "Actual result", "Status"], rows))
        group_rows.append([title, f"`{module}.py`", len(cases), checks,
                           sum(status_of[c.id] == PASS for c in cases)])
    missing = set(results) - used
    if missing:
        sys.exit("Tests without a case in scripts/test_cases.py: "
                 + ", ".join(sorted(".".join(m) for m in missing)))

    rows = []
    for case_id, (requirements, expected) in BROWSER.items():
        r = browser_results.get(case_id, {})
        note(case_id, requirements, r.get("status", NOT_RUN))
        rows.append([case_id, requirements, r.get("what", ""), expected, r.get("actual", "None"),
                     r.get("status", NOT_RUN)])
    browser_table = table("Browser walkthrough", "7,12,26,24,24,7",
                          ["ID", "Requirement", "Steps", "Expected result", "Actual result", "Status"], rows)
    rows = []
    for case_id, (requirements, what, expected) in OTHER.items():
        r = other.get(case_id, {})
        note(case_id, requirements, r.get("status", NOT_RUN))
        rows.append([case_id, requirements, what, expected, r.get("actual", "None"),
                     r.get("status", NOT_RUN)])
    other_table = table("Environment and CI", "7,12,24,24,26,7",
                        ["ID", "Requirement", "Steps", "Expected result", "Actual result", "Status"], rows)

    # NFR-01 and NFR-07 are judged on the whole walkthrough and on the matrices.
    covers["NFR-01"] = [i for i in BROWSER if i not in ("E2E-01",)]
    covers["NFR-07"] = ["This matrix"]
    matrix = []
    for r in REQUIREMENTS:
        ids = covers[r]
        states = Counter(status_of.get(i, PASS) for i in ids)
        matrix.append([r, NAMES[r], ", ".join(ids),
                       ", ".join(f"{states[s]} {s}" for s in (PASS, FAIL, NOT_RUN) if states[s])
                       if r != "NFR-07" else "Complete"])

    count = Counter(status_of.values())
    summary = table("Summary of all test cases", "40,20,20,20",
                    ["Group", "Cases", "Passed", "Automated checks"],
                    [[g[0], g[2], g[4], g[3]] for g in group_rows]
                    + [["Browser walkthrough", len(BROWSER),
                        sum(status_of[i] == PASS for i in BROWSER), "Separate script"],
                       ["Environment and CI", len(OTHER), sum(status_of[i] == PASS for i in OTHER), "None"],
                       ["**Total**", f"**{len(status_of)}**", f"**{count[PASS]}**",
                        f"**{sum(g[3] for g in group_rows)}**"]])
    not_run = [i for i, s in status_of.items() if s == NOT_RUN]
    failed = [i for i, s in status_of.items() if s == FAIL]
    verdict = (f"{count[PASS]} of {len(status_of)} test cases passed and {len(failed)} failed"
               + (f" ({', '.join(failed)})" if failed else "") + ". "
               + (f"Not Executed: {', '.join(not_run)}." if not_run else "Every case was executed."))
    ci = other.get("CI", {}).get("text", "The workflow has not run on GitHub yet, so there are no screenshots "
                                 "and cases CI-01 and CI-02 are reported as Not Executed. The steps are in "
                                 "`docs/GITHUB_GUIDE.md`.")

    text = (DOCS / "STS_template.md").read_text(encoding="utf-8")
    for key, value in {
        "CASES": "\n\n".join(sections), "BROWSER": browser_table, "OTHER": other_table,
        "MAPPING": table("Test cases and automated tests", "12,88", ["Case", "Test functions"], mapping),
        "MATRIX": table("Requirements and test cases", "15,22,43,20",
                        ["Requirement", "Name", "Test cases", "Result"], matrix),
        "SUMMARY": summary, "VERDICT": verdict, "CI": ci,
        "ENVIRONMENT": other.get("ENV-01", {}).get("environment", "Not recorded"),
        "BROWSER_RUN": f"{browser.get('browser', 'Not run')}, {browser.get('run_at', '')[:10]}",
        "TOTAL": totals["tests"], "PASSED": totals["passed"],
        "FAILED": totals["failures"] + totals["errors"], "SKIPPED": totals["skipped"],
        "TIME": totals["time"], "DATE": totals["date"],
    }.items():
        text = text.replace("{{" + key + "}}", str(value))
    (DOCS / "STS.md").write_text(text, encoding="utf-8")
    print(f"docs/STS.md: {verdict}")


if __name__ == "__main__":
    main()
