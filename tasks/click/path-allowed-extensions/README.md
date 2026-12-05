# Restrict click.Path values to allowed file extensions

- **Repository:** https://github.com/pallets/click.git @ `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (8.5.1)
- **Difficulty:** medium | **Category:** param-type-option | **Origin:** human-seed

## Validation evidence

| Gate | Result | Detail |
|---|---|---|
| G0-static | PASS |  |
| G1-applies | PASS | 3 edits |
| G2-fail@base | PASS | 16 fail-to-pass, 0 guard tests pass at baseline |
| G3-pass@ref | PASS | 16 tests, 0 not passing |
| G4-stable | PASS | identical outcomes on re-run |
| G5-regression | PASS | 2350 baseline tests still pass |
| G6-mutation | PASS | killed 19/19 mutants (100%, threshold 70%) |
| G7-spec-align | PASS | all new public names used by tests appear in the instruction |

Fail-to-pass tests: 16 | Pass-to-pass tests: 2350 |
Mutation score: 1.0
