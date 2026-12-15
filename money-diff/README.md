# Money diff: a proof of concept

Every E2E scenario creates loans and checks some of their values. The money diff keeps *all* of them, so a change
that moves money somewhere no step asserts still shows up.

## How it works

1. **Fingerprint.** `MoneyFingerprintHook` (in `fineract-e2e-tests-core`, test code only) runs after each scenario. For
   every loan the scenario created it saves the loan as the API returns it (`associations=repaymentSchedule,
   transactions,charges,multiDisburseDetails`) and its journal entries, one JSON file per scenario. It is off unless
   `FINERACT_MONEY_DIFF_DIR` is set, and it never fails a scenario.
2. **Diff.** `diff.py BASE CHANGED --label ...` compares two runs of the same scenarios and lists every value that
   changed, with a count of the scenarios that changed although every step passed. Before comparing it removes ids,
   names and audit timestamps, turns transaction links into positions, and sorts the lists the API returns in no fixed
   order (`loanChargePaidByList`, `charges`, `transactionRelations`, `disbursementDetails`, same-day payout rows of the
   schedule).
3. **Probe workflow** (`.github/workflows/money-diff-probe.yml`). The same 5 feature files run on five builds of
   develop, then three comparisons go into the run summary.

## Results

Develop 6ff05e1e4, 5 feature files, 181 scenarios (180 with loans, about 860 values each).

| Comparison | Scenarios where money changed | ... and every step still passed |
| --- | --- | --- |
| Same code, run twice (noise) | 0 | - |
| Without the production change of #7299 (FINERACT-3006) | 29 | 26 |
| A planted bug: fee repayments credited to Income from Fees instead of Fees Receivable | 58 | 39 |

Run: https://github.com/Darshanpawar7/fineract/actions/runs/49579637790 (reports in the summary, fingerprints as
artifacts). The two planted variants are in `variants/`.

## Limits

- 5 of 209 feature files; one runner per build.
- Loans only, no savings accounts yet.
- Advisory: nothing fails a build. Which differences are expected is a question for the reviewer.
