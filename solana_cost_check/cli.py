import json
import sys
from typing import List, Optional

from .checks import audit
from .constants import default_path, load_constants
from .load import load_item
from .model import Finding, InputError, count

USAGE = "expected [--json] [--constants FILE] FILE..."


def main(argv: List[str]) -> int:
    as_json = False
    constants_path: Optional[str] = None
    files: List[str] = []
    findings: List[Finding] = []
    try:
        index = 0
        while index < len(argv):
            arg = argv[index]
            if arg == "--json" and not as_json:
                as_json = True
            elif arg == "--constants" and constants_path is None and index + 1 < len(argv) and argv[index + 1] != "":
                index += 1
                constants_path = argv[index]
            elif arg == "" or arg.startswith("--"):
                raise InputError(USAGE)
            else:
                files.append(arg)
            index += 1
        if not files:
            raise InputError(USAGE)
        constants = load_constants(constants_path or default_path())
        for path in files:
            findings.extend(audit(load_item(path), constants))
    except InputError as err:
        print("error: %s" % err, file=sys.stderr)
        return 2
    errors, warns = count(findings, "error"), count(findings, "warn")
    if as_json:
        print(json.dumps({"files": len(files), "errors": errors, "warnings": warns,
                          "findings": [f.as_dict() for f in findings]}, indent=2, sort_keys=True))
    else:
        for f in findings:
            print(f.line())
        print("files: %d, errors: %d, warnings: %d" % (len(files), errors, warns))
    return 1 if errors else 0
