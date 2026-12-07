from typing import Any, List, Optional, Tuple

from .model import InputError, check_keys, fail, flag, maybe_whole, read_json, whole

VERSIONS = ("legacy", "v0", "v1")
TX_KEYS = ("kind", "version", "num_signatures", "precompile_signatures", "instructions", "compute_budget",
           "v1_config", "serialized_size", "num_accounts", "lookup_tables", "stated")
TX_STATED = ("signature_fee", "priority_fee", "total_fee", "cu_limit", "size_ok")
BUDGET_KEYS = ("cu_limit", "cu_price_micro_lamports", "heap_bytes", "loaded_accounts_bytes", "duplicate")
V1_KEYS = ("priority_fee_lamports", "priority_bits", "cu_limit")


class Item:
    def __init__(self, path: str) -> None:
        self.path = path
        self.kind = "tx"
        self.version = "legacy"
        self.signatures = 0
        self.precompiles = 0
        self.instructions: List[Tuple[bool, bool]] = []
        self.cu_limit: Optional[int] = None
        self.price: Optional[int] = None
        self.heap: Optional[int] = None
        self.loaded: Optional[int] = None
        self.duplicate = False
        self.has_v1 = False
        self.v1_fee: Optional[int] = None
        self.v1_bits: Tuple[bool, bool] = (False, False)
        self.v1_limit: Optional[int] = None
        self.size = 0
        self.accounts = 0
        self.tables: List[int] = []
        self.data_len = 0
        self.stated: dict = {}


def parse_stated(path: str, raw: Any, keys: Any) -> dict:
    if raw is None:
        return {}
    data = check_keys(path, raw, keys, "stated")
    out = {}
    for key in keys:
        if key == "size_ok":
            out[key] = None if data[key] is None else flag(path, data[key], "stated size_ok")
        else:
            out[key] = maybe_whole(path, data[key], "stated " + key)
    return out


def parse_tx(path: str, data: dict) -> Item:
    item = Item(path)
    data = check_keys(path, data, TX_KEYS, "the file")
    item.version = data["version"]
    if item.version not in VERSIONS:
        raise fail(path, "version must be legacy, v0 or v1")
    item.signatures = whole(path, data["num_signatures"], "num_signatures")
    pre = check_keys(path, data["precompile_signatures"], ("ed25519", "secp256k1", "secp256r1"), "precompile_signatures")
    item.precompiles = sum(whole(path, pre[k], "precompile " + k) for k in ("ed25519", "secp256k1", "secp256r1"))
    ixs = data["instructions"]
    if not isinstance(ixs, list) or len(ixs) > 1000:
        raise fail(path, "instructions must be a list of at most 1000 items")
    for ix in ixs:
        one = check_keys(path, ix, ("builtin", "migrated"), "an instruction")
        item.instructions.append((flag(path, one["builtin"], "builtin"), flag(path, one["migrated"], "migrated")))
    cb = check_keys(path, data["compute_budget"], BUDGET_KEYS, "compute_budget")
    item.cu_limit = maybe_whole(path, cb["cu_limit"], "cu_limit")
    item.price = maybe_whole(path, cb["cu_price_micro_lamports"], "cu_price_micro_lamports")
    item.heap = maybe_whole(path, cb["heap_bytes"], "heap_bytes")
    item.loaded = maybe_whole(path, cb["loaded_accounts_bytes"], "loaded_accounts_bytes")
    item.duplicate = flag(path, cb["duplicate"], "duplicate")
    if data["v1_config"] is not None:
        v1 = check_keys(path, data["v1_config"], V1_KEYS, "v1_config")
        item.has_v1 = True
        item.v1_fee = maybe_whole(path, v1["priority_fee_lamports"], "priority_fee_lamports")
        bits = v1["priority_bits"]
        if not isinstance(bits, list) or len(bits) != 2:
            raise fail(path, "priority_bits must be a list of two booleans")
        item.v1_bits = (flag(path, bits[0], "priority_bits"), flag(path, bits[1], "priority_bits"))
        item.v1_limit = maybe_whole(path, v1["cu_limit"], "v1 cu_limit")
    item.size = whole(path, data["serialized_size"], "serialized_size")
    item.accounts = whole(path, data["num_accounts"], "num_accounts")
    tables = data["lookup_tables"]
    if not isinstance(tables, list) or len(tables) > 100:
        raise fail(path, "lookup_tables must be a list of at most 100 items")
    item.tables = [whole(path, check_keys(path, t, ("addresses",), "a lookup table")["addresses"], "addresses") for t in tables]
    item.stated = parse_stated(path, data["stated"], TX_STATED)
    return item


def parse_item(path: str, obj: Any) -> Item:
    if not isinstance(obj, dict) or obj.get("kind") not in ("tx", "account"):
        raise fail(path, "kind must be tx or account")
    if obj["kind"] == "tx":
        return parse_tx(path, obj)
    data = check_keys(path, obj, ("kind", "data_len", "stated"), "the file")
    item = Item(path)
    item.kind = "account"
    item.data_len = whole(path, data["data_len"], "data_len")
    item.stated = parse_stated(path, data["stated"], ("rent_exempt_min",))
    return item


def load_item(path: str) -> Item:
    return parse_item(path, read_json(path))
