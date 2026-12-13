"""Assemble docs/OOP_REPORT.md from the four people's files in docs/report/.

    python tools/build_report.py            build the report; exit code 1 if something is missing or unfinished
    python tools/build_report.py --draft    same, but never fails (use it while the sections are still being written)

Each person writes ONE file and only edits their own:
    docs/report/be1.md   Abstraction, architecture, URLs and access
    docs/report/be2.md   Encapsulation, Polymorphism, business rules
    docs/report/db.md    Inheritance, data model, test results
    docs/report/fe.md    Pages, templates and navigation
Edit the ORDER list below to change the order. Any other .md file in docs/report/ is added at the end.
"""
import re
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent  # the ShareRideBack folder (where manage.py is)
DOCS = BACKEND / "docs"
REPORT_DIR = DOCS / "report"
OUTPUT = DOCS / "OOP_REPORT.md"

ORDER = ["be1.md", "be2.md", "db.md", "fe.md"]
PILLARS = ["Abstraction", "Encapsulation", "Inheritance", "Polymorphism"]

INTRO = """# Share-Ride: report on the four OOP pillars

Share-Ride is a ride-sharing web application built with Python and Django. Drivers publish trips, passengers search
for them, see the price, the date, the driver's rating and the free seats, book seats, and rate the driver after the trip.

This report explains where and why the four pillars of object-oriented programming are used in the code:
**abstraction**, **encapsulation**, **inheritance** and **polymorphism**. Each section was written by the person who built
that part and points to real files and classes.

| Where to look | File |
|---|---|
| Installing and running the project | `README.md` |
| Tables, columns and relationships | `docs/DATA_MODEL.md` |
| Business rules and their messages | `docs/RULES.md` |
| Which test proves which requirement | `docs/TEST_PLAN.md` |
| Full output of the last test run | `docs/TEST_RESULTS.txt` |
"""


def test_summary():
    path = DOCS / "TEST_RESULTS.txt"
    if not path.exists():
        return "(No test results saved yet. Run `python tools/save_test_results.py`.)", False
    text = path.read_text(encoding="utf-8", errors="replace")
    date = re.search(r"^Date:\s+(.+)$", text, re.M)
    commit = re.search(r"^Commit:\s+(\S+)", text, re.M)
    summary = re.search(r"^Summary:\s+(.+)$", text, re.M)
    line = (
        f"Last saved run: **{summary.group(1) if summary else 'unknown'}**"
        f" ({date.group(1) if date else 'date unknown'}, commit `{commit.group(1) if commit else '?'}`). "
        "The full output is in [TEST_RESULTS.txt](TEST_RESULTS.txt) and the mapping to the course scenarios is in [TEST_PLAN.md](TEST_PLAN.md)."
    )
    return line, bool(summary and "OK" in summary.group(1) and "FAILED" not in summary.group(1))


def slug(heading):
    text = re.sub(r"[^\w\s-]", "", heading.lower())
    return re.sub(r"\s+", "-", text.strip())


def main():
    draft = "--draft" in sys.argv
    problems = []
    files = [REPORT_DIR / name for name in ORDER]
    extras = sorted(p for p in REPORT_DIR.glob("*.md") if p.name not in ORDER and p.name.lower() != "readme.md") if REPORT_DIR.exists() else []
    parts = []
    for path in files + extras:
        if not path.exists():
            problems.append(f"missing section file: docs/report/{path.name}")
            continue
        body = path.read_text(encoding="utf-8").replace("\r\n", "\n").strip()
        if re.search(r"TODO|<!--\s*TODO", body):
            problems.append(f"unfinished (contains TODO): docs/report/{path.name}")
        # The parts live one folder deeper than the assembled report, so links need one '../' less.
        body = body.replace("](../", "](")
        parts.append(body)

    summary_line, tests_ok = test_summary()
    document = INTRO + "\n" + "\n\n".join(parts)
    if "<!--TEST_SUMMARY-->" in document:
        document = document.replace("<!--TEST_SUMMARY-->", summary_line)
        if not tests_ok:
            problems.append("no passing test run saved in docs/TEST_RESULTS.txt (run tools/save_test_results.py)")

    headings = re.findall(r"^#{2,3} (.+)$", document, re.M)
    for pillar in PILLARS:
        if not any(pillar.lower() in h.lower() for h in headings):
            problems.append(f"no section about {pillar}")

    contents = ["## Contents", ""] + [f"- [{h}](#{slug(h)})" for h in re.findall(r"^## (.+)$", document, re.M)] + [""]
    first_part = document.index("\n## ") if "\n## " in document else len(document)
    document = document[:first_part].rstrip() + "\n\n" + "\n".join(contents) + document[first_part:]

    OUTPUT.write_text(document.rstrip() + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote docs/OOP_REPORT.md ({len(document.split())} words, {len(parts)} of {len(ORDER)} expected sections)")
    for problem in problems:
        print(f"  {'note' if draft else 'PROBLEM'}: {problem}")
    if problems and not draft:
        print("Fix the problems above, or use --draft while the sections are still being written.")
        sys.exit(1)
    print("Report is complete." if not problems else "Draft built.")


if __name__ == "__main__":
    main()
