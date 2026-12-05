#!/bin/bash
# Oracle: apply the validated reference implementation.
set -euo pipefail
cd /app/click
git apply --whitespace=nowarn /solution/solution.patch
