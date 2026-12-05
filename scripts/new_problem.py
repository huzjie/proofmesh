#!/usr/bin/env python3
# Scaffold a problem module and print the snippet to paste into a bundle.
#
#     python scripts/new_problem.py my-1 "a problem I just thought of"
#
# This exists because the first problem anybody adds is also the first time they
# read Problem.__init__, and a five-line scaffold is a better introduction than
# a signature with seven keyword arguments.
import sys

TEMPLATE = (
    "    Problem(\n"
    "        pid=%(pid)r,\n"
    "        title=%(title)r,\n"
    "        field=\"logic\",\n"
    "        assumptions=[\n"
    "            Claim(\"p\", (), \"given\", \"p\"),\n"
    "            Claim(\"implies\", (\"p\", \"q\"), \"lemma\"),\n"
    "        ],\n"
    "        target=Claim(\"q\", (), \"target\", \"q\"),\n"
    "        difficulty=0.2,\n"
    "        tags=(%(pid)r,),\n"
    "    ),\n"
)


def main():
    if len(sys.argv) < 3:
        sys.stderr.write("usage: new_problem.py <pid> <title>")
        sys.stderr.write(chr(10))
        return 2
    pid, title = sys.argv[1], " ".join(sys.argv[2:])
    print("paste into proofmesh/problems/bundle_core.py, inside PROBLEMS:")
    print()
    sys.stdout.write(TEMPLATE % {"pid": pid, "title": title})
    print()
    print("then: python -m proofmesh run --problem %s" % pid)
    print("      python -m unittest tests.test_problems")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
