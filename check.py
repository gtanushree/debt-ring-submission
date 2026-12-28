"""Check the record without trusting us: this file uses none of our other code. Any shop, bank or judge can run it.

    uv run check.py                                     our own record, and what every shop wrote down about it
    uv run check.py some-record.jsonl some-note.txt     any other record, with as many notes as you have

A last-line file is a shop's own note of the newest line it saw. Without those notes we can only say that the lines
fit together. With them we can also say that nobody has put a whole new record in the place of the old one.
"""

import hashlib
import json
import sys
import time
from pathlib import Path

from nacl.signing import VerifyKey

SECONDS_TO_SIGN = 10 * 60


def as_bytes(message):
    return json.dumps(message, sort_keys=True, ensure_ascii=False).encode()


def is_signed(key, message, signature):
    try:
        VerifyKey(bytes.fromhex(key)).verify(as_bytes(message), bytes.fromhex(signature))
        return True
    except Exception:
        return False


def without(field, message):
    return {name: value for name, value in message.items() if name != field}


def counts(slip, before):
    """A shop's first slip decides who its owner is. After that, only a newer slip from the same owner counts."""
    if before and (slip["owner_key"] != before["owner_key"] or slip["signed_at"] <= before["signed_at"]):
        return False
    return is_signed(slip["owner_key"], without("signature", slip), slip["signature"])


def is_open(case):
    return case["missing"] and not case["ended"]


def check(lines):
    """Read every line once. Returns what we found, in plain sentences, and the first line that was changed, if any."""
    slips, cases, newest, clock = {}, {}, "", 0
    for number, line in enumerate(lines, start=1):
        if line.get("previous") != newest or line.get("hash") != hashlib.sha256(as_bytes(without("hash", line))).hexdigest() or line["time"] < clock:
            return [f"Line {number} was changed after it was written. Trust nothing in this file."], number
        newest, clock, kind, body = line["hash"], line["time"], line["kind"], line["body"]

        if kind == "slip" and counts(body, slips.get(body["profile"]["name"])):
            shop = body["profile"]["name"]
            slips[shop] = body
            for case in cases.values():
                if is_open(case) and shop in case["deal"]["shops"] and body["profile"]["may_cancel_up_to"] < case["deal"]["rupees"]:
                    case["ended"] = f"the owner of {shop} took back permission"
        elif kind == "deal" and body["id"] not in cases and body["sign_before"] <= line["time"] + SECONDS_TO_SIGN:
            cases[body["id"]] = {"deal": body, "missing": list(body["shops"]), "ended": None}
        elif kind in ("yes", "no") and body["deal"] in cases:
            case, shop = cases[body["deal"]], body["shop"]
            in_time = is_open(case) and line["time"] <= case["deal"]["sign_before"]
            if in_time and shop in case["deal"]["shops"] and shop in slips and is_signed(slips[shop]["owner_key"], {kind: case["deal"]}, body["signature"]):
                if kind == "no":
                    case["ended"] = f"the owner of {shop} said no"
                elif shop in case["missing"]:
                    case["missing"].remove(shop)

    return [f"{len(lines)} lines read. Each one fits the line before it.", *(how_it_ended(**case) for case in cases.values())], None


def how_it_ended(deal, missing, ended):
    if not missing:
        return f"Deal {deal['id']} takes ₹{deal['rupees']:,} off each of {len(deal['shops'])} bills. Every owner in it signed."
    if ended:
        return f"Deal {deal['id']} did not happen: {ended}."
    if time.time() <= deal["sign_before"]:
        return f"Deal {deal['id']} is still waiting for the owner of {' and '.join(missing)}."
    return f"Deal {deal['id']} did not happen: no signature from the owner of {' and '.join(missing)}."


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # without this Windows cannot print ₹
    named = [Path(name) for name in sys.argv[1:]]
    record, *notes = named or [Path("data/record.jsonl"), *sorted(Path("data").glob("*/last-line.txt"))]
    lines = []
    for number, text in enumerate(record.read_text(encoding="utf-8").splitlines(), start=1):
        try:
            lines.append(json.loads(text))
        except ValueError:
            raise SystemExit(f"Line {number} is not a proper line any more. Trust nothing in this file.")

    found, changed = check(lines)
    print("\n".join(found))
    if changed:
        raise SystemExit(1)

    for note in notes:
        if note.read_text() not in [line["hash"] for line in lines]:
            raise SystemExit(f"{note} names a line that is not in here. Somebody put another record in its place.")
    if notes:
        print(f"{len(notes)} shops wrote down the newest line they saw. All {len(notes)} are in here.")

    print("\nThese keys signed. Ask each owner whether this is really their key:")
    for shop, key in {line["body"]["profile"]["name"]: line["body"]["owner_key"] for line in reversed(lines) if line["kind"] == "slip"}.items():
        print(f"  {shop}: {key[:16]}")
