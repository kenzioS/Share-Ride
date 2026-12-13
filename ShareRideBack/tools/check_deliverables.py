"""Check the 8 deliverables of the course one by one, and the quality of the git history.

    python tools/check_deliverables.py            print the result
    python tools/check_deliverables.py --write    also save it as docs/DELIVERABLES_CHECKLIST.md

Statuses:  OK = ready   WARN = ready but look at it   FAIL = must be fixed   MANUAL = a person has to decide
The exit code is 1 when anything FAILS, so you can run it before the final push.
"""
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent  # the ShareRideBack folder (where manage.py is)
DOCS = BACKEND / "docs"
MIN_TESTS = 50

JUNK = re.compile(
    r"(^|/)(venv|\.venv|env|node_modules|__pycache__)/|\.pyc$|\.sqlite3(\.bak)?$|\.bak$|(^|/)\.env$|\.DS_Store$|Thumbs\.db$"
)
WEAK_WORDS = {"fix", "fixes", "update", "updates", "wip", "test", "tests", "asdf", "changes", "commit", "final", "done", "stuff"}


def run(args, cwd=BACKEND):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def git(*args):
    try:
        done = run(["git", *args])
    except FileNotFoundError:
        return None
    return done.stdout if done.returncode == 0 else None


def result(status, title, *details):
    return {"status": status, "title": title, "details": list(details)}


def find_repo_root():
    top = git("rev-parse", "--show-toplevel")
    return Path(top.strip()) if top else None


# ---------------------------------------------------------------- 1. source code
def check_source():
    details = []
    if not (BACKEND / "manage.py").exists():
        return result("FAIL", "Complete Django project source code", "manage.py not found")
    for label, args in (("manage.py check", ["manage.py", "check"]),
                        ("migrations match the models", ["manage.py", "makemigrations", "--check", "--dry-run"])):
        done = run([sys.executable, *args])
        if done.returncode != 0:
            return result("FAIL", "Complete Django project source code", f"{label} failed:", *(done.stdout + done.stderr).strip().splitlines()[-4:])
        details.append(f"{label}: ok")
    dirty = git("status", "--porcelain")
    if dirty:
        details.append(f"{len(dirty.splitlines())} uncommitted change(s): commit or discard them before submitting")
        return result("WARN", "Complete Django project source code", *details)
    return result("OK", "Complete Django project source code", *details)


# ---------------------------------------------------------------- 2. git history
def check_git(repo):
    title = "Git repository with meaningful commit history"
    if repo is None:
        return result("FAIL", title, "this folder is not a git repository")
    status, details = "OK", []

    tracked = [f for f in (git("ls-files") or "").splitlines() if JUNK.search(f)]
    if tracked:
        status = "FAIL"
        details.append(f"{len(tracked)} junk file(s) are tracked right now, for example: {', '.join(tracked[:3])}")
    else:
        details.append("no junk files (venv, caches, databases, .env) in the current tree")

    log = (git("log", "--no-merges", "--format=%h%x09%an%x09%s") or "").splitlines()
    rows = [line.split("\t", 2) for line in log if line.count("\t") >= 2]
    weak = [(h, s) for h, _a, s in rows if len(s.strip()) < 10 or s.strip().lower() in WEAK_WORDS or not re.search(r"[A-Za-z]{3}", s)]
    authors = {}
    for _h, author, _s in rows:
        authors[author] = authors.get(author, 0) + 1
    details.append(f"{len(rows)} commits by {len(authors)} author(s): " + ", ".join(f"{a} ({n})" for a, n in sorted(authors.items(), key=lambda x: -x[1])))
    if weak:
        status = "WARN" if status == "OK" else status
        details.append(f"{len(weak)} commit(s) with an unclear message, for example: " + "; ".join(f"{h} '{s}'" for h, s in weak[:4]))
    if len(authors) < 2:
        status = "WARN" if status == "OK" else status
        details.append("only one author: the history should show the whole team's work")

    added = (git("log", "--all", "--diff-filter=A", "--name-only", "--format=@@%h %s") or "").splitlines()
    ever, current = [], ""
    for line in added:
        if line.startswith("@@"):
            current = line[2:]
        elif line and JUNK.search(line):
            ever.append((line, current))
    if ever:
        status = "WARN" if status == "OK" else status
        names = sorted({name for name, _c in ever})
        details.append(f"junk files were committed EARLIER in the history (not in the current tree): {', '.join(names[:4])}"
                       f"{' ...' if len(names) > 4 else ''}, first in commit '{ever[0][1][:60]}'")
        details.append("do NOT rewrite shared history before the presentation; be ready to say it was fixed later and ignored via .gitignore")
    return result(status, title, *details)


# ---------------------------------------------------------------- 3. README
def check_readme(repo):
    title = "README.md with installation and execution instructions"
    candidates = [p for base in (repo, BACKEND) if base for p in base.glob("*") if p.name.lower() == "readme.md"]
    if not candidates:
        return result("FAIL", title, "no README.md found")
    best = max(candidates, key=lambda p: len(p.read_text(encoding="utf-8", errors="replace")))
    text = best.read_text(encoding="utf-8", errors="replace").lower()
    wanted = {"install": "install", "virtual environment": "venv", "dependencies": "pip install", "migrations": "migrate",
              "run the server": "runserver", "run the tests": "manage.py test"}
    missing = [name for name, word in wanted.items() if word not in text]
    lines = len([line for line in text.splitlines() if line.strip()])
    where = best.relative_to(repo) if repo else best.name
    if lines < 15 or len(missing) > 1:
        return result("FAIL", title, f"{where} has {lines} non-empty lines; missing: {', '.join(missing) or 'nothing'}")
    return result("OK" if not missing else "WARN", title, f"{where}: {lines} lines" + (f"; missing: {', '.join(missing)}" if missing else "; covers install, run and test"))


# ---------------------------------------------------------------- 4. models + relationships
def check_data_model():
    title = "Database models and explanation of object relationships"
    if not (DOCS / "DATA_MODEL.md").exists():
        return result("FAIL", title, "docs/DATA_MODEL.md is missing: run  python tools/gen_data_model.py")
    done = run([sys.executable, "tools/gen_data_model.py", "--check"])
    if done.returncode != 0:
        return result("FAIL", title, "docs/DATA_MODEL.md is out of date: run  python tools/gen_data_model.py")
    if not (DOCS / "images" / "erd.png").exists():
        return result("WARN", title, "document is up to date, but docs/images/erd.png is missing")
    return result("OK", title, "docs/DATA_MODEL.md matches the models and has the ER diagram")


# ---------------------------------------------------------------- 5. report
def check_report():
    title = "Short report explaining the four OOP pillars"
    path = DOCS / "OOP_REPORT.md"
    if not path.exists():
        return result("FAIL", title, "docs/OOP_REPORT.md is missing: run  python tools/build_report.py")
    text = path.read_text(encoding="utf-8", errors="replace")
    headings = re.findall(r"^#{2,3} (.+)$", text, re.M)
    missing = [p for p in ("Abstraction", "Encapsulation", "Inheritance", "Polymorphism") if not any(p.lower() in h.lower() for h in headings)]
    details = [f"{len(text.split())} words"]
    if missing:
        return result("FAIL", title, f"no section about: {', '.join(missing)}")
    if re.search(r"TODO", text):
        return result("FAIL", title, "the report still contains TODO")
    newer = [p.name for p in (DOCS / "report").glob("*.md") if p.stat().st_mtime > path.stat().st_mtime]
    if newer:
        return result("WARN", title, f"{', '.join(newer)} changed after the report was built: run  python tools/build_report.py")
    return result("OK", title, *details, "all four pillars have a section")


# ---------------------------------------------------------------- 6. tests
def check_tests():
    title = "Test cases and test results"
    details, status = [], "OK"
    plan, results = DOCS / "TEST_PLAN.md", DOCS / "TEST_RESULTS.txt"
    if not plan.exists():
        return result("FAIL", title, "docs/TEST_PLAN.md is missing")
    if "TODO" in plan.read_text(encoding="utf-8", errors="replace"):
        status = "WARN"
        details.append("docs/TEST_PLAN.md still has TODO rows: owners must fill in their test names (python tools/list_tests.py --ids)")
    done = run([sys.executable, "tools/list_tests.py", "--ids"])
    count = len([line for line in done.stdout.splitlines() if line.strip()]) if done.returncode == 0 else 0
    details.append(f"{count} tests found (required: at least {MIN_TESTS})")
    if count < MIN_TESTS:
        status = "FAIL"
    if not results.exists():
        return result("FAIL", title, *details, "docs/TEST_RESULTS.txt is missing: run  python tools/save_test_results.py")
    saved = results.read_text(encoding="utf-8", errors="replace")
    summary = re.search(r"^Summary:\s+(.+)$", saved, re.M)
    ran = re.search(r"Ran (\d+) tests", summary.group(1)) if summary else None
    if not summary or "OK" not in summary.group(1) or "FAILED" in summary.group(1):
        return result("FAIL", title, *details, f"the saved test run did not pass: {summary.group(1) if summary else 'no summary'}")
    details.append(f"saved run: {summary.group(1)}")
    if ran and int(ran.group(1)) != count:
        status = "WARN" if status == "OK" else status
        details.append(f"the saved run had {ran.group(1)} tests but there are {count} now: run  python tools/save_test_results.py")
    return result(status, title, *details)


# ---------------------------------------------------------------- 7 and 8: found by looking, decided by people
def find_files(repo, patterns):
    root = repo or BACKEND
    found = []
    for pattern in patterns:
        found += [p for p in root.rglob(pattern) if not any(part in ("node_modules", "venv", ".venv", ".git") for part in p.parts)]
    return found


def check_demo(repo):
    title = "Demonstration of the running application"
    videos = find_files(repo, ["*.mp4", "*.mov", "*.mkv", "*.webm"])
    notes = [p for p in (DOCS / "DEMO.md", DOCS / "screenshots") if p.exists()]
    if videos or notes:
        return result("OK", title, "found: " + ", ".join(p.name for p in videos + notes))
    return result("MANUAL", title, "this is shown live on the day. Prepare: python manage.py seed_demo --reset, a backup screen recording, and the demo script")


def check_presentation(repo):
    title = "Presentation explaining design decisions and functionality"
    decks = find_files(repo, ["*.pptx", "*.ppt", "*.odp", "*.key", "slides*.pdf", "presentation*.pdf"])
    if decks:
        return result("OK", title, "found: " + ", ".join(p.name for p in decks[:3]))
    return result("MANUAL", title, "no slide deck file found in the repository (FE owns it). Add it, or confirm where it is shared")


def main():
    repo = find_repo_root()
    checks = [check_source(), check_git(repo), check_readme(repo), check_data_model(), check_report(), check_tests(), check_demo(repo), check_presentation(repo)]
    lines = []
    for number, item in enumerate(checks, 1):
        lines.append(f"[{item['status']:6s}] {number}. {item['title']}")
        lines += [f"           - {detail}" for detail in item["details"]]
    ready = sum(1 for c in checks if c["status"] in ("OK", "WARN"))
    manual = sum(1 for c in checks if c["status"] == "MANUAL")
    failed = sum(1 for c in checks if c["status"] == "FAIL")
    lines += ["", f"{ready} of 8 deliverables ready, {manual} need a person, {failed} to fix."]
    print("\n".join(lines))

    if "--write" in sys.argv:
        out = ["# Deliverables checklist", "", f"Generated by `python tools/check_deliverables.py --write` on {datetime.now():%Y-%m-%d %H:%M}.", "",
               "| # | Deliverable | Status | Notes |", "|---|---|---|---|"]
        for number, item in enumerate(checks, 1):
            out.append(f"| {number} | {item['title']} | {item['status']} | {'; '.join(item['details']).replace('|', '/')} |")
        out += ["", f"{ready} of 8 ready, {manual} need a person, {failed} to fix.", ""]
        (DOCS / "DELIVERABLES_CHECKLIST.md").write_text("\n".join(out), encoding="utf-8", newline="\n")
        print("Saved docs/DELIVERABLES_CHECKLIST.md")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
