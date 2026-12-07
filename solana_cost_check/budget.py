from .constants import Constants
from .fees import Add, differs, effective_limit
from .load import Item


def check_budget(add: Add, item: Item, c: Constants) -> int:
    check = "compute-budget"
    limit, note = effective_limit(item, c)
    add(check, "info", "effective compute unit limit %d (%s; cap %d)" % (limit, note, c.v["max_cu_limit"]))
    differs(add, check, "cu_limit", item.stated.get("cu_limit"), limit, "compute units")
    if item.heap is not None:
        if item.heap % 1024 != 0:
            add(check, "error", "heap_bytes %d is not a multiple of 1024" % item.heap)
        if item.heap < c.v["heap_min"] or item.heap > c.v["heap_max"]:
            add(check, "error", "heap_bytes %d is outside %d to %d" % (item.heap, c.v["heap_min"], c.v["heap_max"]))
    if item.loaded is not None and (item.loaded == 0 or item.loaded > c.v["max_loaded_accounts_bytes"]):
        add(check, "error", "loaded_accounts_bytes %d must be above 0 and at most %d" % (item.loaded, c.v["max_loaded_accounts_bytes"]))
    if item.duplicate:
        add(check, "error", "DuplicateInstruction: a compute budget instruction appears twice")
    return limit
