import os
from typing import Any, Dict, List

from .model import InputError, check_keys, fail, read_json, whole

INT_KEYS = ("lamports_per_signature", "lamports_per_byte", "account_storage_overhead", "max_permitted_data_length",
            "default_ix_cu", "builtin_ix_cu", "max_cu_limit", "heap_min", "heap_max", "max_loaded_accounts_bytes",
            "packet_data_size", "v1_max_size", "v1_max_signatures", "v1_max_accounts", "v1_max_instructions",
            "alt_max_addresses")
ALL_KEYS = ("as_of",) + INT_KEYS + ("superseded_lamports_per_byte", "sources")


class Constants:
    def __init__(self) -> None:
        self.as_of = ""
        self.v: Dict[str, int] = {}
        self.superseded: List[int] = []


def default_path() -> str:
    # The dated constants ship inside the package, so an installed wheel finds them too.
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "constants.json")


def load_constants(path: str) -> Constants:
    data = check_keys(path, read_json(path), ALL_KEYS, "the constants file")
    out = Constants()
    as_of = data["as_of"]
    if not (isinstance(as_of, str) and len(as_of) == 10 and as_of[4] == "-" and as_of[7] == "-"):
        raise fail(path, "as_of must be a date YYYY-MM-DD")
    out.as_of = as_of
    sources: Any = data["sources"]
    if not isinstance(sources, dict):
        raise fail(path, "sources must be an object")
    for key in INT_KEYS:
        out.v[key] = whole(path, data[key], key)
        if not isinstance(sources.get(key), str) or not sources[key]:
            raise fail(path, "sources has no link for %s" % key)
    if out.v["heap_min"] > out.v["heap_max"]:
        raise fail(path, "heap_min is above heap_max")
    old = data["superseded_lamports_per_byte"]
    if not isinstance(old, list):
        raise fail(path, "superseded_lamports_per_byte must be a list")
    out.superseded = [whole(path, n, "superseded_lamports_per_byte entry") for n in old]
    return out
