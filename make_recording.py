"""Record one real run for page/index.html, so that the page also tells the story when nothing is running.

    uv run make_recording.py      needs start.py running in another window, and begins that network again, twice

It presses the same buttons as the page. Nothing in the recording is typed in by hand.
"""

import json
from pathlib import Path

from attacks import ATTACKS
from keys import Refused
from play import screen

FILE = Path("page/recording.js")


def press(address, **body):
    return screen("POST", address, json=body)


def look():
    return screen("GET", "story")


def play_until_the_last_yes():
    """A fresh start, up to the moment when only one owner has not said yes. Returns that shop and the deal, or None if no ring worked."""
    press("fresh")
    story = look()
    for folder, desk in story["now"]["desks"].items():
        for line in desk["questions"]:
            press(f"number/{folder}", quote=line["quote"], rupees=line["rupees"])
    try:
        deal = press(f"find-ring/{next(iter(story['shops']))}")
    except Refused:
        return None
    *first, last = [folder_of(shop, story) for shop in deal["shops"]]
    for folder in first:
        press(f"yes/{folder}/{deal['id']}")
    return last, deal["id"]


def folder_of(shop, story):
    return next(folder for folder, name in story["shops"].items() if name == shop)


def record_stop():
    """A run of its own: the last owner presses Stop, and the deal is dead."""
    if waiting := play_until_the_last_yes():
        last, _ = waiting
        press(f"stop/{last}")
        return look()["moments"][-1]


def record_story():
    """The whole story: pull the plug, plug it in, the last yes, the check, three more rings, and every attack."""
    if waiting := play_until_the_last_yes():
        last, deal_id = waiting
        press(f"plug/{last}/out")
        press(f"plug/{last}/in")
        press(f"yes/{last}/{deal_id}")
        press("check")
        grow(times=3)
    for name in ATTACKS:
        press(f"attack/{name}")
    return look()


def grow(times):
    for _ in range(times):
        try:
            press(f"grow/{next(iter(look()['shops']))}")
        except Refused as reason:
            print(f"No more rings: {reason}.")
            return


def put_together(story, stopped):
    """The page reads one diary, so the Stop from its own run is placed right after the last yes before it.
    And it shows the record as it was when we checked it."""
    del story["now"]
    if story["check"]:
        story["record"] = story["record"][: story["check"]["lines"]]
    if stopped:
        before = [moment for moment in story["moments"] if moment["name"].startswith("yes-")][-1]
        story["moments"].append({**stopped, "since": before["upto"], "upto": before["upto"]})
    return {**story, "live": False, "attack_names": screen("GET", "attacks")}


if __name__ == "__main__":
    stopped = record_stop()
    run = put_together(record_story(), stopped)
    FILE.write_text(f"// One real run, written by make_recording.py on {run['recorded']}.\nconst RECORDING = {json.dumps(run, ensure_ascii=False)};\n", encoding="utf-8")
    print(f"{FILE}: {', '.join(moment['name'] for moment in run['moments'])}, {len(run['growth'])} more rings, {len(run['attacks'])} attacks.")
    print(f"Claude's answers: {run['moments'][-1]['claude']}")
    for line in [line for desk in run["moments"][0]["desks"].values() for line in desk["questions"]]:
        print(f"Asked the owner about “{line['quote']}”: Claude read {line['claude_read']}, our code read {line['rupees']}.")
