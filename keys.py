"""Signatures and fingerprints. A shop signs with its private key, and anyone can check with its public key."""

import hashlib
import json
import time
from functools import lru_cache

from nacl.encoding import HexEncoder
from nacl.exceptions import BadSignatureError
from nacl.signing import SigningKey, VerifyKey

from settings import LETTER_IS_FRESH_FOR


class Refused(Exception):
    """Someone said no. The message is the reason, in plain words."""


def load_key(file):
    """Read a private key, or make one the first time."""
    if not file.exists():
        file.parent.mkdir(parents=True, exist_ok=True)
        new = file.with_suffix(".new")
        new.touch(mode=0o600)  # only we may read it
        new.write_text(SigningKey.generate().encode(HexEncoder).decode())
        new.replace(file)
    return SigningKey(file.read_text(), HexEncoder)


def public_half(key):
    return key.verify_key.encode(HexEncoder).decode()


def as_bytes(message):
    """The same message always gives the same bytes, whatever order its fields are in."""
    return json.dumps(message, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()


def fingerprint(message):
    """A short code that only this exact message has. Change one letter and the code is a different one."""
    return hashlib.sha256(as_bytes(message)).hexdigest()


def sign(key, message):
    return key.sign(as_bytes(message)).signature.hex()


def is_signed(public_key, message, signature):
    try:
        # AB and ab are the same bytes. We take only one spelling, so nobody can use the same signature twice.
        return signature == signature.lower() and checks_out(public_key, as_bytes(message), signature)
    except (AttributeError, BadSignatureError, ValueError, TypeError):
        return False


@lru_cache(maxsize=10_000)  # the same check always gives the same answer, so we remember it
def checks_out(public_key, message, signature):
    VerifyKey(public_key, HexEncoder).verify(message, HexEncoder.decode(signature))
    return True


def write_letter(key, sender, to, body):
    """Wrap a message so the reader knows who sent it, who it is for, and when."""
    letter = {"from": sender, "to": to, "time": time.time(), "body": body}
    return {**letter, "signature": sign(key, letter)}


def is_written_by(public_key, letter):
    unsigned = {field: value for field, value in letter.items() if field != "signature"}
    return is_signed(public_key, unsigned, letter.get("signature"))


def open_letter(letter, sender, me, public_key, already_seen):
    """Return what the letter says, or refuse it if anything about it is off. `public_key` is the key of `sender`."""
    if letter.get("from") != sender:
        raise Refused(f"this letter says it is from {letter.get('from')}, not from {sender}")
    if not is_written_by(public_key, letter):
        raise Refused(f"the signature does not match the key of {sender}")
    if letter["to"] != me:
        raise Refused(f"this letter was written to {letter['to']}, not to {me}")
    if abs(time.time() - letter["time"]) > LETTER_IS_FRESH_FOR:
        raise Refused("this letter is too old")
    if letter["signature"] in already_seen:
        raise Refused("this letter was already used once")

    already_seen.add(letter["signature"])
    return letter["body"]
