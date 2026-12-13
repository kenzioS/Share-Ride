"""One command that answers: is the project healthy?

    python tools/check.py          (inside your virtual environment, from the ShareRideBack folder)

It runs the checks we agreed on before every pull request:
  1. Django's own system check
  2. "migrations match the models" (nobody forgot makemigrations, nobody edited a model silently)
  3. "docs/DATA_MODEL.md matches the models" (if it fails: python tools/gen_data_model.py)
  4. the whole test suite
"""
import subprocess
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent  # the ShareRideBack folder (where manage.py is)

STEPS = [
    ("Django system check", ["manage.py", "check"]),
    ("Migrations match the models", ["manage.py", "makemigrations", "--check", "--dry-run"]),
    ("Data model document is up to date", ["tools/gen_data_model.py", "--check"]),
    ("Tests", ["manage.py", "test"]),
]


def main():
    failed = []
    for title, args in STEPS:
        started = time.time()
        result = subprocess.run([sys.executable, *args], cwd=BACKEND, capture_output=True, text=True)
        seconds = time.time() - started
        ok = result.returncode == 0
        print(f"[{'OK' if ok else 'FAIL'}] {title}  ({seconds:.1f}s)")
        if not ok:
            failed.append(title)
            lines = (result.stdout + result.stderr).strip().splitlines()
            print("\n".join("      " + line for line in lines[-25:]))
        elif title == "Tests":
            summary = [line for line in result.stderr.splitlines() if line.startswith(("Ran ", "OK", "FAILED"))]
            print("      " + " | ".join(summary))
    print()
    print("ALL CHECKS PASSED" if not failed else "FAILED: " + ", ".join(failed))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
