from .constants import Constants
from .fees import Add, differs
from .load import Item


def check_tx_size(add: Add, item: Item, c: Constants) -> None:
    check = "size-and-rent"
    limit = c.v["v1_max_size"] if item.version == "v1" else c.v["packet_data_size"]
    fits = item.size <= limit
    add(check, "info", "%s transaction: serialized size %d of %d bytes" % (item.version, item.size, limit))
    if not fits:
        add(check, "error", "serialized size %d is above the %d-byte limit for %s" % (item.size, limit, item.version))
    stated = item.stated.get("size_ok")
    if stated is not None and stated != fits:
        add(check, "error", "stated size_ok %s but expected %s" % (str(stated).lower(), str(fits).lower()))
    if item.version == "v1":
        for what, have, key in (("signatures", item.signatures, "v1_max_signatures"), ("accounts", item.accounts, "v1_max_accounts"),
                                ("instructions", len(item.instructions), "v1_max_instructions")):
            if have > c.v[key]:
                add(check, "error", "v1 allows at most %d %s; this has %d" % (c.v[key], what, have))
    if item.tables and item.version != "v0":
        add(check, "error", "address lookup tables are only allowed on v0 transactions, not %s" % item.version)
    for number, addresses in enumerate(item.tables, 1):
        if addresses > c.v["alt_max_addresses"]:
            add(check, "error", "lookup table %d has %d addresses; the limit is %d" % (number, addresses, c.v["alt_max_addresses"]))


def check_rent(add: Add, item: Item, c: Constants) -> None:
    check = "size-and-rent"
    size = c.v["account_storage_overhead"] + item.data_len
    minimum = size * c.v["lamports_per_byte"]
    add(check, "info", "(%d + %d data bytes) x %d = %d lamports rent-exempt minimum" % (
        c.v["account_storage_overhead"], item.data_len, c.v["lamports_per_byte"], minimum))
    if item.data_len > c.v["max_permitted_data_length"]:
        add(check, "error", "data_len %d is above the %d-byte account limit" % (item.data_len, c.v["max_permitted_data_length"]))
    stated = item.stated.get("rent_exempt_min")
    if stated is not None and stated != minimum:
        old = [rate for rate in c.superseded if size * rate == stated]
        if old:
            add(check, "error", "superseded-rent-constant: stated rent_exempt_min %d uses %d lamports per byte; the current rate is %d" % (
                stated, old[0], c.v["lamports_per_byte"]))
        else:
            differs(add, check, "rent_exempt_min", stated, minimum)
