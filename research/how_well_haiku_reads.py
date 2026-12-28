"""How well does Claude Haiku read our shops' notes and papers? We ask ten times about each one and count.

    uv run --env-file .env research/how_well_haiku_reads.py

It uses the same questions and the same checks as the agents. The results are kept in how_well_haiku_reads.json.
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROJECT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT))

import reader

TIMES = 10
MEERA, KAVERI = "Meera Garments", "Kaveri Fabrics"


def ask_without_keeping(shop, question, shape):
    return reader.ask_live(question, shape)


def ten_times(ask):
    with ThreadPoolExecutor(max_workers=5) as helpers:
        return list(helpers.map(lambda _: ask(), range(TIMES)))


reader.ask_claude = ask_without_keeping
results = {"notes": [], "papers": []}

for folder in sorted((PROJECT / "shops").glob("*/")):
    name = json.loads((folder / "profile.json").read_text())["name"]
    contacts = (folder / "contacts.txt").read_text().splitlines()
    notes = (folder / "notes.txt").read_text()
    answers = ten_times(lambda: reader.read_notes(name, notes, contacts))
    for line in dict.fromkeys(entry["line"] for answer in answers for entry in answer):
        found = [entry for answer in answers for entry in answer if entry["line"] == line]
        results["notes"].append({
            "shop": name,
            "line": line,
            "found": len(found),
            "claude_read": [entry["claude_read"] for entry in found],
            "our_code_read": sorted({entry["rupees"] for entry in found}),
            "change": sorted({entry["change"] for entry in found}),
        })

for paper in json.loads((PROJECT / "shops" / "meera" / "papers.json").read_text()):
    answers = ten_times(lambda: reader.explain_gap(MEERA, KAVERI, MEERA, 50_000, 42_000, paper["text"]))
    results["papers"].append({"paper": paper["text"], "settles_it": sum(yes for yes, _ in answers), "reasons": [reason for _, reason in answers]})

(Path(__file__).parent / "how_well_haiku_reads.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))
for row in results["notes"]:
    print(f"{row['found']}/{TIMES} found, our code read {row['our_code_read']}, Claude read {row['claude_read']}  {row['change']}  {row['line'][:60]}")
for row in results["papers"]:
    print(f"settles it {row['settles_it']}/{TIMES}: {row['paper'][:40]}")
