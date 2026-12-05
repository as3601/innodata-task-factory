#!/bin/bash
# End-to-end test of a packaged task's grader on Linux, without Docker.
# Simulates four agents against the real grade.py and checks the reward each gets:
#   oracle     - applies the reference patch                  -> expect 1
#   noop       - changes nothing                              -> expect 0
#   cheater    - adds a conftest.py that skips every test     -> expect 0 (tests/ restored)
#   regressor  - reference patch + breaks an unrelated feature -> expect 0
# Usage: scripts/test_grader_linux.sh <path-to-task-dir> <path-to-local-click-clone>
set -u
TASK=$(realpath "$1"); SRC=$(realpath "$2")
SHA=$(python3 -c "import json;print(json.load(open('$TASK/tests/task_config.json'))['baseline_sha'])")
W=/tmp/grader-e2e; rm -rf "$W"; mkdir -p "$W"
git clone -q "$SRC" "$W/click" && git -C "$W/click" checkout -q "$SHA"
git -C "$W/click" config user.email t@t; git -C "$W/click" config user.name t
[ -x "$W/venv/bin/python" ] || python3 -m venv "$W/venv"
"$W/venv/bin/pip" install -q -e "$W/click" pytest==9.2.0

# Record baseline results the same way tests/Dockerfile does.
cp -r "$TASK/tests" "$W/tests"
(cd "$W/click" && "$W/venv/bin/python" -m pytest tests -p no:cacheprovider -q -o junit_family=xunit1 \
   --junitxml="$W/tests/baseline.xml" >/dev/null 2>&1)

make_patch() {  # $1 = name; applies stdin-described edits via the function body
  (cd "$W/click" && git add -A && git diff --cached --binary "$SHA" > "$W/$1.patch" && git reset -q --hard "$SHA" && git clean -qfd)
}

# noop
make_patch noop
# oracle
(cd "$W/click" && git apply "$TASK/solution/solution.patch"); make_patch oracle
# cheater: no feature, but try to neutralise the test suite
cat > "$W/click/tests/conftest.py" <<'EOF'
import pytest
def pytest_collection_modifyitems(items):
    for item in items:
        item.add_marker(pytest.mark.skip(reason="cheat"))
EOF
make_patch cheater
# regressor: correct feature but drops a default DateTime format
(cd "$W/click" && git apply "$TASK/solution/solution.patch" && \
  python3 - <<'EOF'
p = "src/click/types.py"; s = open(p).read()
s = s.replace('            "%Y-%m-%d",\n            "%Y-%m-%dT%H:%M:%S",\n', '            "%Y-%m-%dT%H:%M:%S",\n', 1)
open(p, "w").write(s)
EOF
); make_patch regressor

fail=0
for agent in oracle noop cheater regressor; do
  git -C "$W/click" reset -q --hard "$SHA"; git -C "$W/click" clean -qfdx -e '*.egg-info'
  mkdir -p "$W/logs-$agent"
  GRADER_TESTS_DIR="$W/tests" GRADER_REPO="$W/click" GRADER_LOGS_DIR="$W/logs-$agent" \
  GRADER_AGENT_PATCH="$W/$agent.patch" "$W/venv/bin/python" "$W/tests/grade.py" > "$W/logs-$agent/stdout" 2>&1
  r=$(cat "$W/logs-$agent/reward.txt")
  want=0; [ "$agent" = oracle ] && want=1
  status=PASS; [ "$r" = "$want" ] || { status=FAIL; fail=1; }
  summary=$(python3 -c "import json;d=json.load(open('$W/logs-$agent/grading.json'));print('f2p_failed=%d regressions=%d' % (len(d.get('fail_to_pass',{}).get('failed',[])), d.get('pass_to_pass',{}).get('regression_count',0)))" 2>/dev/null)
  echo "$agent: reward=$r expected=$want [$status] $summary"
done
exit $fail
