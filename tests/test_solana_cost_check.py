import contextlib
import io
import os
import unittest
from typing import Any, Dict, List, Optional, Tuple

from solana_cost_check.checks import audit
from solana_cost_check.cli import main
from solana_cost_check.constants import default_path, load_constants
from solana_cost_check.fees import effective_limit, priority_ceil
from solana_cost_check.load import parse_item
from solana_cost_check.model import U64_MAX, Finding, InputError

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SAMPLES = os.path.join(ROOT, "samples")
CONSTANTS = load_constants(default_path())


def tx(version: str = "legacy", sigs: int = 1, pre: Tuple[int, int, int] = (0, 0, 0), plain: int = 1,
       builtin: int = 0, **over: Any) -> Dict[str, Any]:
    ixs = [{"builtin": False, "migrated": False} for _ in range(plain)]
    ixs += [{"builtin": True, "migrated": False} for _ in range(builtin)]
    out: Dict[str, Any] = {
        "kind": "tx", "version": version, "num_signatures": sigs,
        "precompile_signatures": {"ed25519": pre[0], "secp256k1": pre[1], "secp256r1": pre[2]},
        "instructions": ixs,
        "compute_budget": {"cu_limit": None, "cu_price_micro_lamports": None, "heap_bytes": None,
                           "loaded_accounts_bytes": None, "duplicate": False},
        "v1_config": None, "serialized_size": 200, "num_accounts": 3, "lookup_tables": [], "stated": None}
    for key, value in over.items():
        if key in out["compute_budget"]:
            out["compute_budget"][key] = value
        else:
            out[key] = value
    return out


def stated(**kw: Any) -> Dict[str, Any]:
    out: Dict[str, Any] = {"signature_fee": None, "priority_fee": None, "total_fee": None, "cu_limit": None, "size_ok": None}
    out.update(kw)
    return out


def run(obj: Dict[str, Any]) -> List[Finding]:
    return audit(parse_item("t.json", obj), CONSTANTS)


def has(found: List[Finding], severity: str, part: str) -> bool:
    return any(f.severity == severity and part in f.message for f in found)


def errors(found: List[Finding]) -> int:
    return len([f for f in found if f.severity == "error"])


def limit_of(obj: Dict[str, Any]) -> int:
    return effective_limit(parse_item("t.json", obj), CONSTANTS)[0]


def account(size: int, rent: Optional[int] = None) -> Dict[str, Any]:
    return {"kind": "account", "data_len": size, "stated": {"rent_exempt_min": rent}}


def cli(args: List[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def sample(name: str) -> str:
    return os.path.join(SAMPLES, name)


class SolanaCostTests(unittest.TestCase):
    def test_signature_fee_with_precompiles(self) -> None:
        good = run(tx(pre=(1, 0, 0), stated=stated(signature_fee=10000)))
        self.assertEqual(errors(good), 0)
        self.assertTrue(has(good, "info", "= 10000 lamports"))
        bad = run(tx(pre=(1, 0, 0), stated=stated(signature_fee=5000)))
        self.assertTrue(has(bad, "error", "stated signature_fee 5000 but expected 10000"))
        self.assertTrue(has(bad, "warn", "precompile-sigs-ignored"))
        self.assertTrue(has(run(tx(sigs=2, pre=(0, 1, 1))), "info", "= 20000 lamports"))

    def test_priority_fee_ceiling(self) -> None:
        self.assertEqual(priority_ceil(1, 1), 1)
        self.assertEqual(priority_ceil(1000000, 200000), 200000)
        self.assertEqual(priority_ceil(U64_MAX, U64_MAX), U64_MAX)
        found = run(tx(cu_limit=1, cu_price_micro_lamports=1, stated=stated(priority_fee=0)))
        self.assertTrue(has(found, "error", "stated priority_fee 0 but expected 1"))
        self.assertTrue(has(found, "warn", "floor-not-ceil"))

    def test_priority_fee_uses_limit_not_consumed(self) -> None:
        obj = tx(cu_limit=200000, cu_price_micro_lamports=1000000, stated=stated(priority_fee=50000))
        self.assertTrue(has(run(obj), "error", "stated priority_fee 50000 but expected 200000"))
        obj["stated"] = stated(priority_fee=200000, total_fee=205000)
        self.assertEqual(errors(run(obj)), 0)

    def test_default_cu_mixed_builtins(self) -> None:
        self.assertEqual(limit_of(tx(plain=2, builtin=1)), 403000)
        self.assertEqual(limit_of(tx(plain=8)), 1400000)
        self.assertEqual(limit_of(tx(plain=0, builtin=2)), 6000)
        migrated = tx(plain=0)
        migrated["instructions"] = [{"builtin": True, "migrated": True}]
        self.assertEqual(limit_of(migrated), 200000)
        self.assertEqual(limit_of(tx(cu_limit=2000000)), 1400000)

    def test_v1_priority_total_and_one_bit_invalid(self) -> None:
        cfg = {"priority_fee_lamports": 5000, "priority_bits": [True, True], "cu_limit": 200000}
        both = run(tx("v1", v1_config=cfg, stated=stated(priority_fee=5000, total_fee=10000)))
        self.assertEqual(errors(both), 0)
        cfg = {"priority_fee_lamports": 5000, "priority_bits": [True, False], "cu_limit": 200000}
        self.assertTrue(has(run(tx("v1", v1_config=cfg)), "error", "one bit set is invalid"))
        cfg = {"priority_fee_lamports": 5000, "priority_bits": [False, False], "cu_limit": 200000}
        self.assertTrue(has(run(tx("v1", v1_config=cfg, stated=stated(priority_fee=5000))), "error", "expected 0 lamports"))
        cfg = {"priority_fee_lamports": 5000, "priority_bits": [True, True], "cu_limit": 200000}
        wrong = run(tx("v1", v1_config=cfg, stated=stated(priority_fee=1000)))
        self.assertTrue(has(wrong, "error", "v1-total-as-per-cu"))

    def test_v1_missing_cu_limit_is_zero(self) -> None:
        cfg = {"priority_fee_lamports": None, "priority_bits": [False, False], "cu_limit": None}
        obj = tx("v1", v1_config=cfg)
        self.assertEqual(limit_of(obj), 0)
        obj["stated"] = stated(cu_limit=200000)
        self.assertTrue(has(run(obj), "error", "stated cu_limit 200000 but expected 0"))

    def test_heap_multiple_of_1024(self) -> None:
        self.assertEqual(errors(run(tx(heap_bytes=65536))), 0)
        self.assertTrue(has(run(tx(heap_bytes=40000)), "error", "not a multiple of 1024"))
        self.assertTrue(has(run(tx(heap_bytes=1024)), "error", "is outside 32768 to 262144"))
        self.assertTrue(has(run(tx(heap_bytes=263168)), "error", "is outside 32768 to 262144"))

    def test_duplicate_compute_budget_ix(self) -> None:
        self.assertTrue(has(run(tx(duplicate=True)), "error", "DuplicateInstruction"))
        self.assertEqual(errors(run(tx(duplicate=False))), 0)

    def test_size_1232_vs_4096(self) -> None:
        self.assertEqual(errors(run(tx("v0", serialized_size=1232))), 0)
        self.assertTrue(has(run(tx("v0", serialized_size=1233)), "error", "above the 1232-byte limit for v0"))
        self.assertEqual(errors(run(tx("v1", serialized_size=1233))), 0)
        self.assertTrue(has(run(tx("v1", serialized_size=4097)), "error", "above the 4096-byte limit for v1"))
        self.assertTrue(has(run(tx("v0", serialized_size=1233, stated=stated(size_ok=True))), "error", "stated size_ok true but expected false"))

    def test_alt_on_v1_rejected_and_256_cap(self) -> None:
        self.assertTrue(has(run(tx("v1", lookup_tables=[{"addresses": 1}])), "error", "only allowed on v0"))
        self.assertTrue(has(run(tx("legacy", lookup_tables=[{"addresses": 1}])), "error", "only allowed on v0"))
        self.assertEqual(errors(run(tx("v0", lookup_tables=[{"addresses": 256}]))), 0)
        self.assertTrue(has(run(tx("v0", lookup_tables=[{"addresses": 257}])), "error", "has 257 addresses; the limit is 256"))
        self.assertTrue(has(run(tx("v1", sigs=13)), "error", "v1 allows at most 12 signatures"))

    def test_rent_5080_token_account(self) -> None:
        self.assertTrue(has(run(account(0, 650240)), "info", "= 650240 lamports"))
        self.assertEqual(errors(run(account(0, 650240))), 0)
        self.assertEqual(errors(run(account(165, 1488440))), 0)
        self.assertTrue(has(run(account(165, 2039280)), "error", "superseded-rent-constant"))
        self.assertTrue(has(run(account(165, 2039281)), "error", "stated rent_exempt_min 2039281 but expected 1488440"))

    def test_rent_over_10mib_error(self) -> None:
        self.assertEqual(errors(run(account(10485760))), 0)
        self.assertTrue(has(run(account(10485761)), "error", "above the 10485760-byte account limit"))

    def test_bad_constants_exit_2(self) -> None:
        with self.assertRaises(InputError):
            load_constants(sample("bad_constants.json"))
        code, out, err = cli(["--constants", sample("bad_constants.json"), sample("ok_account.json")])
        self.assertEqual((code, out), (2, ""))
        self.assertIn("the constants file is missing key alt_max_addresses", err)
        code, out, err = cli(["--bogus"])
        self.assertEqual((code, out, err), (2, "", "error: expected [--json] [--constants FILE] FILE..." + chr(10)))
        self.assertEqual(cli(["--constants"])[0], 2)
        self.assertEqual(cli([sample("missing.json")])[0], 2)
        with self.assertRaises(InputError):
            parse_item("t.json", tx("v2"))
        with self.assertRaises(InputError):
            parse_item("t.json", tx(sigs=-1))

    def test_cli_clean_sample_exit_0(self) -> None:
        names = ["ok_transfer.json", "ok_v1.json", "ok_account.json"]
        code, out, err = cli([sample(n) for n in names])
        self.assertEqual((code, err), (0, ""))
        self.assertIn("files: 3, errors: 0, warnings: 0", out)

    def test_cli_bad_sample_exit_1(self) -> None:
        code, out, err = cli([sample(n) for n in ("bad_tx.json", "bad_v1.json", "bad_account.json")])
        self.assertEqual((code, err), (1, ""))
        for part in ("precompile-sigs-ignored", "floor-not-ceil", "DuplicateInstruction", "v1-total-as-per-cu", "superseded-rent-constant"):
            self.assertIn(part, out)
        self.assertIn("files: 3, errors: 16, warnings: 2", out)


if __name__ == "__main__":
    unittest.main()
