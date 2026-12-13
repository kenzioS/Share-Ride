"""Run the whole test suite and save the full output to docs/TEST_RESULTS.txt.

    python tools/save_test_results.py

This is one of the deliverables ("test cases and test results"). Run it on the final code, then commit the file.
The exit code is the test suite's own, so a failing run is never mistaken for a good one.
"""
import os
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent  # the ShareRideBack folder (where manage.py is)
TARGET = BACKEND / "docs" / "TEST_RESULTS.txt"


def git(*args):
    try:
        done = subprocess.run(["git", *args], cwd=BACKEND, capture_output=True, text=True)
        return done.stdout.strip() if done.returncode == 0 else ""
    except FileNotFoundError:
        return ""


def main():
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    done = subprocess.run(
        [sys.executable, "manage.py", "test", "-v", "2"],
        cwd=BACKEND, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )
    output = done.stdout + done.stderr
    summary = [line for line in output.splitlines() if line.startswith(("Ran ", "OK", "FAILED"))]
    import django

    header = [
        "Share-Ride test results",
        f"Date:    {datetime.now():%Y-%m-%d %H:%M}",
        f"Commit:  {git('rev-parse', '--short', 'HEAD') or '(not a git checkout)'}"
        + (" (uncommitted changes present)" if git("status", "--porcelain") else ""),
        f"Python:  {platform.python_version()}   Django: {django.get_version()}",
        "Command: python manage.py test -v 2",
        f"Summary: {' | '.join(summary) if summary else '(no summary found)'}",
        "-" * 78,
        "",
    ]
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text("\n".join(header) + output, encoding="utf-8", newline="\n")
    print(f"Saved {TARGET.relative_to(BACKEND)}: {' | '.join(summary)}")
    sys.exit(done.returncode)


if __name__ == "__main__":
    main()
