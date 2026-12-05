#!/usr/bin/env bash
# The pre-push check: everything CI runs, runnable locally in one command.
#
# Order matters.  Compilation first (cheap, catches syntax), then unit tests,
# then the smoke run, then examples.  A failure at any step stops the run, so the
# message you read is the earliest real problem.
set -euo pipefail

cd "$(dirname "$0")/.."

echo "== compile"
python -m compileall -q proofmesh tests examples

echo "== unit tests"
python -m unittest discover -s tests -t . -q

echo "== doctor"
python -m proofmesh doctor

echo "== examples"
for f in examples/0*.py; do
    python "$f" > /dev/null
    echo "   ok $f"
done

echo
echo "all checks passed"
