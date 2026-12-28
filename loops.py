"""Finding a ring by asking around, and choosing one. There is no list of all the debts anywhere.

We ask each shop we owe: "does the money you owe come back to me?" It asks the shops it owes, and so on.
A shop learns who is in the rings that run through it, and the smallest amount on the way. The shop that starts a
search signs a ticket for it, so nobody can go around asking about other people's debts in another shop's name.

Then we choose. A ring is worth no more to us than what we trust its least trusted shop with, however much it offers.
"""

from concurrent.futures import ThreadPoolExecutor, wait
from itertools import zip_longest

import trust
from keys import Refused, open_letter, write_letter
from settings import MOST_SHOPS_IN_A_RING, SECONDS_TO_SEARCH, in_rupees


def new_ticket(agent):
    """Proof that we started this search ourselves, just now. Every shop on the way passes it on."""
    return write_letter(agent.pen(), agent.name, "everyone", "we are looking for a ring")


def find_rings(agent, path, ticket, smallest=float("inf")):
    """`path` lists the shops so far, each owing the next, and ends with us. We ask everyone at the same time."""
    story, rings, asked = agent.story(), [], []
    helpers = ThreadPoolExecutor(max_workers=50)
    seconds = SECONDS_TO_SEARCH - len(path)
    for (owes, shop), rupees in agent.book.accounts(story).items():
        if owes != agent.name:
            continue
        amount = min(smallest, rupees, story.limit(agent.name))
        if shop == path[0]:
            rings.append({"shops": path, "rupees": amount})
        elif shop not in path and len(path) < MOST_SHOPS_IN_A_RING:
            asked.append(helpers.submit(ask_next, agent, [*path, shop], ticket, amount, seconds))
    wait(asked, timeout=seconds)  # when time is up, we go on with the answers we have
    helpers.shutdown(wait=False)
    answers = [rings, *(answer.result() for answer in asked if answer.done())]
    return [ring for turn in zip_longest(*answers) for ring in turn if ring]  # one from each in turn, so nobody can bury the others


def ask_next(agent, path, ticket, amount, seconds):
    """Ask the last shop on `path` to carry on. Keep only the rings that follow the rules."""
    question = {"question": "does this come back?", "path": path, "smallest": amount, "ticket": ticket}
    try:
        rings = agent.ask(path[-1], question, wait=seconds)["rings"][:50]  # more than enough
        return [ring for ring in rings if follows_the_rules(ring, path, amount)]
    except Exception as reason:  # whatever goes wrong at another shop must not stop our search
        agent.note(f"Asked {path[-1]}, but no: {reason}.")
        return []


def follows_the_rules(ring, path, amount):
    shops = ring["shops"]
    if shops[: len(path)] != path or len(set(shops)) != len(shops) or len(shops) > MOST_SHOPS_IN_A_RING:
        return False
    return type(ring["rupees"]) is int and 0 < ring["rupees"] <= amount


def carry_on_searching(agent, sender, request):
    path, ticket = request["path"], request["ticket"]
    if path[-2:] != [sender, agent.name]:
        raise Refused("that question did not come from the shop before us")
    open_letter(ticket, path[0], "everyone", agent.look_up(path[0])["public_key"], set())  # refuses, unless the first shop really asked
    owes_us = agent.book.accounts(agent.story()).get((sender, agent.name))
    if not owes_us:
        raise Refused(f"{sender} does not owe us, so it has no business asking")
    return {"rings": find_rings(agent, path, ticket, min(request["smallest"], owes_us))}


# Choosing

def best_first(agent, rings):
    """Meet every shop once, then put the ring first that cancels the most debt, counting only what we trust."""
    story, others = agent.story(), []
    for ring in rings:
        others += [shop for shop in ring["shops"][1:] if shop not in others]

    met = {}
    for shop in others:
        try:
            met[shop] = meet(agent, shop, story)
        except Exception as reason:
            agent.note(f"Will not deal with {shop}: {reason}.")
    agent.met = met  # for the owner's screen
    weighed = [weigh(ring, met, story) for ring in rings if all(shop in met for shop in ring["shops"][1:])]
    return sorted(weighed, key=cancels, reverse=True)


def cancels(ring):
    return ring["rupees"] * len(ring["shops"])


def meet(agent, shop, story):
    """Read a shop's public profile, then look up what we trust it with. A profile is a claim, a finished deal is proof."""
    profile = {**agent.read_profile(shop), "trust": trust.trust_of(agent.name, story)[shop], "free": trust.still_free(agent.name, story)[shop]}
    agent.note(f"Read the profile of {shop}. Owner {profile['owner']}, may cancel up to {in_rupees(profile['may_cancel_up_to'])}. We trust it with {in_rupees(profile['trust'])}.")
    return profile


def weigh(ring, met, story):
    """What this ring is worth to us, and what decided it."""
    worth, why = ring["rupees"], f"we trust every shop in it with {in_rupees(ring['rupees'])} or more"
    for shop in ring["shops"][1:]:
        them = met[shop]
        if them["free"] < worth:
            tied_up = f", and {in_rupees(them['trust'] - them['free'])} of that waits in another deal" if them["free"] < them["trust"] else ""
            worth, why = them["free"], f"we trust {shop} with only {in_rupees(them['trust'])}{tied_up}"
        if them["may_cancel_up_to"] < worth:
            worth, why = them["may_cancel_up_to"], f"the owner of {shop} allows only {in_rupees(them['may_cancel_up_to'])}"
    if problem := story.not_allowed({"shops": ring["shops"], "rupees": worth}):
        worth, why = 0, problem
    return {"shops": ring["shops"], "offered": ring["rupees"], "rupees": worth, "why": why}


def tell_the_owner(agent, offers):
    """Write down every ring that came back, and why we chose the first."""
    for ring in offers:
        offered, worth = in_rupees(ring["offered"] * len(ring["shops"])), in_rupees(cancels(ring))
        through = " and ".join(ring["shops"][1:])
        if ring is not offers[0] or not ring["rupees"]:
            verdict = "Turned down"
        else:
            verdict = "Chose" if ring["rupees"] == ring["offered"] else f"Chose {worth} of the"
        agent.note(f"{verdict} {offered} through {through}: {ring['why']}.")
