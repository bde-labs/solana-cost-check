from typing import List

from .budget import check_budget
from .constants import Constants
from .fees import check_priority_fee, check_signature_fee, effective_limit
from .load import Item
from .model import Finding
from .size import check_rent, check_tx_size


def audit(item: Item, c: Constants) -> List[Finding]:
    out: List[Finding] = []

    def add(check: str, severity: str, message: str) -> None:
        out.append(Finding(item.path, check, severity, message))

    if item.kind == "account":
        check_rent(add, item, c)
        return out
    sig_fee = check_signature_fee(add, item, c)
    check_priority_fee(add, item, c, sig_fee, effective_limit(item, c)[0])
    check_budget(add, item, c)
    check_tx_size(add, item, c)
    return out
