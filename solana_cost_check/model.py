import json
from typing import Any, Dict, List

MAX_BYTES = 1000000
MAX_INT = 10 ** 18
U64_MAX = 2 ** 64 - 1
MICRO = 1000000


class InputError(Exception):
    """Bad input: the command line prints one stderr line and exits 2."""


class Finding:
    def __init__(self, file: str, check: str, severity: str, message: str) -> None:
        self.file = file
        self.check = check
        self.severity = severity
        self.message = message

    def line(self) -> str:
        return "%s: %s %s: %s" % (self.file, self.check, self.severity, self.message)

    def as_dict(self) -> Dict[str, str]:
        return {"file": self.file, "check": self.check, "severity": self.severity, "message": self.message}


def count(findings: List[Finding], severity: str) -> int:
    return len([f for f in findings if f.severity == severity])


def fail(path: str, reason: str) -> InputError:
    return InputError("%s: %s" % (path, reason))


def read_json(path: str) -> Any:
    try:
        with open(path, "rb") as handle:
            raw = handle.read(MAX_BYTES + 1)
    except OSError:
        raise fail(path, "cannot read file")
    if len(raw) > MAX_BYTES:
        raise fail(path, "larger than %d bytes" % MAX_BYTES)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise fail(path, "not valid UTF-8")
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        raise fail(path, "invalid JSON")


def check_keys(path: str, obj: Any, keys: Any, what: str) -> Dict[str, Any]:
    if not isinstance(obj, dict):
        raise fail(path, "%s must be an object" % what)
    for key in keys:
        if key not in obj:
            raise fail(path, "%s is missing key %s" % (what, key))
    for key in obj:
        if key not in keys:
            raise fail(path, "%s has unknown key %s" % (what, key))
    return obj


def whole(path: str, value: Any, what: str) -> int:
    if type(value) is not int or value < 0 or value > MAX_INT:
        raise fail(path, "%s must be a non-negative integer" % what)
    return value


def maybe_whole(path: str, value: Any, what: str) -> Any:
    return None if value is None else whole(path, value, what)


def flag(path: str, value: Any, what: str) -> bool:
    if type(value) is not bool:
        raise fail(path, "%s must be true or false" % what)
    return value
