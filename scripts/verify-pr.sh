#!/bin/sh
# Current F01 offline deterministic check; not the complete release gate.
set -eu
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests -p 'test_*.py'
git diff --check
