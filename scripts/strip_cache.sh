#!/usr/bin/env bash
# Remove bytecode caches before publishing.
#
# `__pycache__` directories are the most common accidental commit in a Python
# repository, and they are also the most common cause of "I changed the file and
# nothing happened".  Running this before a publish fixes both.
set -euo pipefail

cd "$(dirname "$0")/.."

find . -type d -name __pycache__ -prune -exec rm -rf {} +
find . -type f -name '*.pyc' -delete

echo "bytecode caches removed"
find . -name '*.py' -not -path './.git/*' | wc -l | xargs echo "python files:"
