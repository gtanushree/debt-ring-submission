"""Play the whole story in the terminal, as all four owners. Needs start.py running. Play it again, and see what the trust is good for."""

from pathlib import Path

from keys import Refused
from settings import PAGE_PORT, in_rupees
from web import talk

CODE = Path("data/owner-code.txt")


def screen(method, page, **what):
    """Press the same buttons as the screen does."""
    return talk("the screen", method, f"http://127.0.0.1:{PAGE_PORT}/{page}", wait=120, headers={"Owner-Code": CODE.read_text()}, **what)


def show(title, shops):
    """Who owes whom, and what Meera trusts each shop with."""
    print(f"\n{title}")
    for name, folder in shops.items():
        for debt in screen("GET", f"desk/{folder}").get("accounts", []):
            if debt["owes"] == name:
                print(f"  {name} owes {debt['owed']} {in_rupees(debt['rupees'])}")
    for shop, rupees in screen("GET", "desk/meera").get("trust", {}).items():
        print(f"  Meera Garments trusts {shop} with {in_rupees(rupees)}")


def answer_questions(shops):
    """Where Claude and our own code read a different number, the owner decides. Here they agree with our code."""
    for name, folder in shops.items():
        for line in screen("GET", f"desk/{folder}").get("questions", []):
            print(f"\n{name} wrote “{line['quote']}”. Claude read {in_rupees(line['claude_read'])}. Our own code read {in_rupees(line['rupees'])}.")
            screen("POST", f"number/{folder}", json={"quote": line["quote"], "rupees": line["rupees"]})
            print(f"  The owner of {name} says: {in_rupees(line['rupees'])}")


def play(shops):
    answer_questions(shops)
    show("Before", shops)
    deal = screen("POST", "find-ring/meera")
    print(f"\nThe deal: take {in_rupees(deal['rupees'])} off every bill in {' > '.join(deal['shops'])}")
    for shop in deal["shops"]:
        screen("POST", f"yes/{shops[shop]}/{deal['id']}")
        print(f"  The owner of {shop} says yes")
    show("After", shops)


def show_diaries(shops):
    print("\nWhat every agent did, and why")
    entries = [entry for folder in shops.values() for entry in screen("GET", f"desk/{folder}").get("diary", [])]
    for entry in sorted(entries, key=lambda entry: entry["time"]):
        if " asked: " not in entry["text"] and " answered: " not in entry["text"]:  # every letter is in two diaries. We show the sender's
            print(f"  {entry['shop']}: {entry['text']}")


def say_who_read(shops):
    """Claude's saved answers are real, but nobody should take them for live ones."""
    answers = [screen("GET", f"desk/{folder}").get("claude", {}) for folder in shops.values()]
    live, saved = (sum(answer.get(way, 0) for answer in answers) for way in ("live", "saved"))
    print(f"\nClaude's answers so far: {live} live, {saved} saved from an earlier run.")


if __name__ == "__main__":
    try:
        shops = {profile["name"]: folder for folder, profile in screen("GET", "shops").items()}
    except (Refused, FileNotFoundError):
        raise SystemExit("The shops are not open. Run start.py first, in another window.")
    try:
        play(shops)
    except Refused as reason:
        print(f"\nNo deal: {reason}.")
    show_diaries(shops)
    say_who_read(shops)
