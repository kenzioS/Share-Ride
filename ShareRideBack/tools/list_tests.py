"""List every test in the project, so the test plan can use their real names.

    python tools/list_tests.py            tests grouped by file and class, with counts
    python tools/list_tests.py --ids      one full test name per line (copy these into docs/TEST_PLAN.md)
"""
import os
import sys
import unittest
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent  # the ShareRideBack folder (where manage.py is)
sys.path.insert(0, str(BACKEND))
os.chdir(BACKEND)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()
from django.test.runner import DiscoverRunner  # noqa: E402


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


def main():
    ids = sorted(test.id() for test in flatten(DiscoverRunner(verbosity=0).build_suite()))
    if "--ids" in sys.argv:
        print("\n".join(ids))
        return
    by_class = {}
    for test_id in ids:
        module_and_class, _, _name = test_id.rpartition(".")
        by_class.setdefault(module_and_class, 0)
        by_class[module_and_class] += 1
    for module_and_class, count in by_class.items():
        print(f"{count:4d}  {module_and_class}")
    print(f"\n{len(ids)} tests in total")
    broken = [i for i in ids if "_FailedTest" in i]
    if broken:
        print("WARNING: some test files could not be imported:", *broken, sep="\n  ")


if __name__ == "__main__":
    main()
