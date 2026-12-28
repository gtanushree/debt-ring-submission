"""The numbers the rules use. Each owner's own limit is in shops/<name>/profile.json."""

import sys

sys.stdout.reconfigure(encoding="utf-8")  # without this, Windows cannot print ₹. Every program here except check.py reads this file

MODEL = "claude-haiku-5-5"

RECORD_ADDRESS = "http://127.0.0.1:8000"
PAGE_PORT = 8010

MOST_SHOPS_IN_A_RING = 5  # a question stops travelling after this many shops
STRANGER_LIMIT = 2_000    # rupees; the most we risk with a shop that has finished nothing with anyone we know
MINUTES_TO_SIGN = 10      # a deal that is not fully signed by then is dead
DAYS_A_SLIP_LASTS = 30    # after that the agent may do nothing until its owner signs again

LETTER_IS_FRESH_FOR = 30  # seconds; older letters are refused
LONGEST_LETTER = 50_000   # bytes; ours have about 1,500. A longer one is refused unread, or a stranger could fill our diary
SECONDS_TO_ANSWER = 30    # how long we wait for an agent, which may be waiting for others
SECONDS_TO_SEARCH = MOST_SHOPS_IN_A_RING + 1  # then we choose. Each shop further along gets a second less, so its answer is back in time


def in_rupees(amount):
    """₹1,65,000, as India writes it: the last three digits, then groups of two."""
    front, back = str(amount)[:-3], str(amount)[-3:]
    while front:
        front, back = front[:-2], f"{front[-2:]},{back}"
    return f"₹{back}"
