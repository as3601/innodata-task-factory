# Negative controls (the validator must reject these)

| Control | Injected defect | Expected gate | Caught by | Result |
|---|---|---|---|---|
| neg-already-implemented | tests only exercise clamp behaviour that already exists | G2-fail@base | G2-fail@base | PASS |
| neg-buggy-reference | reference solution forgets to lower-case the file name | G3-pass@ref | G3-pass@ref | PASS |
| neg-leaky-instruction | instruction names the hidden test file | G0-static | G0-static | PASS |
| neg-regression | reference solution also drops the default '%Y-%m-%d' DateTime format | G5-regression | G5-regression | PASS |
| neg-unspecified-api | tests call a method that the instruction never describes | G7-spec-align | G7-spec-align | PASS |
| neg-weak-tests | feature tests only smoke-test the happy path | G6-mutation | G6-mutation | PASS |
