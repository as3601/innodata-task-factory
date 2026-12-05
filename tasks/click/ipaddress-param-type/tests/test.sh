#!/bin/bash
# Grades the agent's change: hidden feature tests (fail-to-pass) + full regression suite
# (pass-to-pass). Writes /logs/verifier/reward.txt (1 or 0) and grading.json.
mkdir -p /logs/verifier
python3 /tests/grade.py || echo 0 > /logs/verifier/reward.txt
