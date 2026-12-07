from typing import Callable, Optional, Tuple

from .constants import Constants
from .load import Item
from .model import MICRO, U64_MAX

Add = Callable[[str, str, str], None]


def differs(add: Add, check: str, label: str, stated: Optional[int], expected: int, unit: str = "lamports") -> bool:
    """Report a stated number that is present and different; True when it differs."""
    if stated is None or stated == expected:
        return False
    add(check, "error", "stated %s %d but expected %d %s" % (label, stated, expected, unit))
    return True


def effective_limit(item: Item, c: Constants) -> Tuple[int, str]:
    """The compute unit limit the runtime uses, and a short note on where it came from."""
    cap = c.v["max_cu_limit"]
    if item.version == "v1":
        if item.v1_limit is None:
            return 0, "v1 with no limit set"
        return min(item.v1_limit, cap), "v1 requested %d" % item.v1_limit
    if item.cu_limit is not None:
        return min(item.cu_limit, cap), "requested %d" % item.cu_limit
    total = 0
    for builtin, migrated in item.instructions:
        total += c.v["builtin_ix_cu"] if builtin and not migrated else c.v["default_ix_cu"]
    return min(total, cap), "default for %d instructions, uncapped %d" % (len(item.instructions), total)


def priority_ceil(price: int, limit: int) -> int:
    return min(U64_MAX, -(-(price * limit) // MICRO))


def priority_floor(price: int, limit: int) -> int:
    return min(U64_MAX, (price * limit) // MICRO)


def v1_priority(item: Item) -> Optional[int]:
    """SIMD-0385: the total in lamports when both bits are set, 0 when neither, None when invalid."""
    first, second = item.v1_bits
    if first and second:
        return item.v1_fee or 0
    return 0 if not first and not second else None


def check_signature_fee(add: Add, item: Item, c: Constants) -> int:
    check, rate = "signature-fee", c.v["lamports_per_signature"]
    fee = (item.signatures + item.precompiles) * rate
    add(check, "info", "(%d signatures + %d precompile signatures) x %d = %d lamports" % (item.signatures, item.precompiles, rate, fee))
    if differs(add, check, "signature_fee", item.stated.get("signature_fee"), fee):
        if item.precompiles and item.stated["signature_fee"] == item.signatures * rate:
            add(check, "warn", "precompile-sigs-ignored: stated signature_fee counts only the transaction signatures")
    return fee


def check_priority_fee(add: Add, item: Item, c: Constants, sig_fee: int, limit: int) -> None:
    check = "priority-fee"
    if item.version == "v1":
        fee = v1_priority(item)
        if fee is None:
            add(check, "error", "v1 priority_bits must both be set or both be clear; one bit set is invalid")
            return
        add(check, "info", "v1 total priority fee %d lamports (priority_bits %s)" % (fee, "set" if item.v1_bits[0] else "clear"))
        wrong = priority_ceil(item.v1_fee or 0, limit)
        stated = item.stated.get("priority_fee")
        if stated is not None and stated != fee and stated == wrong:
            add(check, "error", "v1-total-as-per-cu: stated priority_fee %d treats the v1 total as a price per compute unit; the total is %d lamports" % (stated, fee))
        else:
            differs(add, check, "priority_fee", stated, fee)
    else:
        price = item.price or 0
        fee = priority_ceil(price, limit)
        add(check, "info", "ceil(%d micro-lamports x limit %d / %d) = %d lamports" % (price, limit, MICRO, fee))
        stated = item.stated.get("priority_fee")
        if differs(add, check, "priority_fee", stated, fee) and stated == priority_floor(price, limit):
            add(check, "warn", "floor-not-ceil: stated priority_fee is the rounded-down value")
    differs(add, check, "total_fee", item.stated.get("total_fee"), sig_fee + fee)
