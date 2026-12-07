# solana-cost-check

Catch stale Solana cost assumptions (an old rent rate, a wrong fee, an over-limit compute budget) in made-up transaction and account summaries.

[![Checks](https://github.com/bde-labs/solana-cost-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/solana-cost-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/solana-cost-check solana-cost-check path/to/summary.json

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/solana-cost-check
solana-cost-check path/to/summary.json

# Or clone the repository and run the module on the bundled synthetic samples
git clone https://github.com/bde-labs/solana-cost-check.git && cd solana-cost-check
python3 -B -m solana_cost_check samples/ok_transfer.json
python3 -B -m solana_cost_check samples/bad_account.json
bash check
```

Output of `python3 -B -m solana_cost_check samples/bad_account.json` (exit code 1):

```text
samples/bad_account.json: size-and-rent info: (128 + 165 data bytes) x 5080 = 1488440 lamports rent-exempt minimum
samples/bad_account.json: size-and-rent error: superseded-rent-constant: stated rent_exempt_min 2039280 uses 6960 lamports per byte; the current rate is 5080
files: 1, errors: 1, warnings: 0
```

An offline recheck of made-up Solana transaction and account summaries against the costs a wallet, fee estimator or dashboard says they have. It restates rules from the Agave validator code and the Solana Improvement Documents (SIMD-0096, 0194, 0385, 0437) as of the dated constants file `solana_cost_check/constants.json` (2026-11-26), which gives a source link for every value. It is a teaching and regression aid on made-up data, not a fee estimator for live trading and not financial advice. No real addresses, signatures, keys or transactions; no network and no RPC calls.

## Run

    python3 -B -m solana_cost_check [--json] [--constants FILE] FILE...
    bash check

Exit 0 when no finding is an error, 1 when any is, 2 for bad input, a bad constants file or bad usage. Each FILE is one JSON object: a transaction summary (`"kind": "tx"`) or an account summary (`"kind": "account"`); see the samples folder. All numbers are integers: lamports and micro-lamports, never floats. A stated value of null means not stated.

## Checks

1. signature-fee: (signatures + ed25519, secp256k1 and secp256r1 precompile signatures) x lamports per signature. A stated fee that leaves the precompile signatures out also gets the warning precompile-sigs-ignored.
2. priority-fee: legacy and v0 pay ceil(price in micro-lamports x compute unit limit / 1,000,000), on the limit and not on the units used, with a saturating u64; stated floor values get floor-not-ceil. A v1 transaction carries a total in lamports, valid only when both priority bits are set (neither means 0); a total read as a price per unit is v1-total-as-per-cu. The total fee is signature plus priority.
3. compute-budget: the effective limit is the requested one or the default (3,000 per non-migrated builtin, 200,000 for any other instruction), capped at 1,400,000; v1 with no limit set means 0. The heap must be a multiple of 1,024 in range, loaded account bytes non-zero and capped, and a duplicate compute budget instruction is an error.
4. size-and-rent: 1,232 bytes for legacy and v0, 4,096 for v1 with caps on signatures, accounts and instructions; lookup tables only on v0 and up to 256 addresses each; rent-exempt minimum = (128 + data bytes) x lamports per byte, at most 10 MiB of data. A stated minimum computed at a superseded rate is superseded-rent-constant.
5. check: runs the unit tests and the samples offline.

A future rent or limit change is an edit to `solana_cost_check/constants.json`, not to the code. SIMD-0596 and SIMD-0698 are drafts and are not in the constants.

Out of scope: parsing raw transaction bytes, signature verification, block or writable-account budgets, staking, inflation and rewards, tips, and any RPC.

## Contributing

Bug reports, new made-up summaries and constant updates that cite Agave code or a SIMD are welcome.
Open an issue at https://github.com/bde-labs/solana-cost-check/issues or start a thread at https://github.com/bde-labs/solana-cost-check/discussions.
Run `bash check` before you send a pull request; it must exit 0.
