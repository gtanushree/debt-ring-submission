"""Saving things so that a program can be killed at any moment and still start again.

We name the encoding every time. Without that, Windows picks one that has no ₹.
"""

import json


def read(file, otherwise=None):
    if not file.exists():
        return otherwise
    try:
        return json.loads(file.read_text(encoding="utf-8"))
    except ValueError as mistake:
        raise ValueError(f"{file} is not written properly: {mistake}") from None


def save(file, content):
    """Write a new file next to the old one, then swap them in one step. So there is never half a file."""
    file.parent.mkdir(parents=True, exist_ok=True)
    new = file.with_suffix(".new")
    new.write_text(json.dumps(content, indent=2, ensure_ascii=False), encoding="utf-8")
    new.replace(file)


def read_lines(file):
    """One entry per line. If we were killed while adding the last line, nobody was told about it yet, so we drop it."""
    if not file.exists():
        return []
    text = file.read_text(encoding="utf-8")
    whole = text[: text.rfind("\n") + 1]
    if whole != text:
        file.write_text(whole, encoding="utf-8")
    return [json.loads(line) for line in whole.split("\n") if line]


def add_line(file, entry):
    with file.open("a", encoding="utf-8") as lines:
        lines.write(json.dumps(entry) + "\n")
