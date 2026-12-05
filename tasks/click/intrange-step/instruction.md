# Support a `step` constraint on `click.IntRange`

Users want options such as "port offset in multiples of 5" or "batch size in steps of 8".
Extend `click.IntRange` with a new keyword-only-in-practice argument `step`
(added after the existing `clamp` argument):

    click.IntRange(min=None, max=None, min_open=False, max_open=False, clamp=False, step=None)

## Rules
- `step=None` (the default) keeps today's behaviour exactly.
- `step` must be a positive `int` (`>= 1`). Anything else - `0`, negatives, floats,
  strings, or `bool` - raises `TypeError("step must be a positive integer.")` from the
  constructor. The value is stored on the instance as `.step`.
- Alignment is counted from an *anchor*: `min` when `min` is given (even if `min_open`
  is true), otherwise `0`. A value is valid only if `(value - anchor) % step == 0`.
  With no `min`, negative values are aligned the same way (e.g. `-4` is valid for `step=4`).
- The existing range check (and clamping, when `clamp=True`) happens **first**. Only a
  value that is in range (after any clamping) is checked for alignment. So an
  out-of-range value reports the usual "not in the range" error, and a clamped value
  must still be aligned or it fails.
- A misaligned value fails through `ParamType.fail` (usage error, exit code 2) with:

      {value} is not a multiple of {step} counting from {anchor}.

  e.g. `17 is not a multiple of 5 counting from 0.`
- When `step` is set, the range description used in help text and `repr` gets a
  ` step {step}` suffix: help shows `[0<=x<=100 step 5]` and
  `repr(click.IntRange(0, 100, step=5))` is `<IntRange 0<=x<=100 step 5>`.
- `to_info_dict()` output must not change (do not add a `step` key).
- `click.FloatRange` does **not** gain a `step` argument.

---
**Environment.** The `click` repository is checked out at `/app/click`
(version 8.5.1, commit `cf19179e8e2f`) and installed in editable mode.
Implement the feature in the library source code. Existing tests must keep passing; do not
modify or delete existing tests (any changes to `tests/` are discarded before grading).
