"""How many rupees we trust each shop with.

Two shops build a road between them by finishing deals together, as wide as the rupees they cancelled.
Our trust in a shop is the widest way from us to it, and a way is only as wide as its narrowest road.
Fake shops can build wide roads to each other, but not one to us, so each of them stays a stranger.
A shop proven to have lied has no roads any more, in everyone's eyes, and never builds a new one.
"""

from settings import STRANGER_LIMIT
from settle import pairs


def roads(story):
    """{the two shops: rupees they have cancelled together}"""
    width, liars = {}, proven_liars(story)
    for what, about in list(story.happened):  # a copy, because the story may grow while we read
        if what == "done":
            deal = about
            for road in {frozenset(pair) for pair in pairs(deal["shops"])}:  # a set, so a ring of two shops builds one road, not two
                width[road] = width.get(road, 0) + deal["rupees"]
    return {road: rupees for road, rupees in width.items() if not road & liars}


def proven_liars(story):
    return {about for what, about in list(story.happened) if what == "caught"}


def trust_of(me, story):
    """{every other shop: the most rupees we will tie up with it}. A stranger gets a small start, a proven liar nothing.

    Every yes or no to a ring comes from these numbers, so a new rule about whom we deal with belongs here.
    """
    width = roads(story)
    reach = {me: float("inf")}  # shop -> the widest way to it that we have found so far
    better = True
    while better:  # walk every road again, until no shop can be reached by a wider way
        better = False
        for (one, other), rupees in width.items():
            for here, there in ((one, other), (other, one)):
                way = min(reach.get(here, 0), rupees)
                if way > reach.get(there, 0):
                    reach[there] = way
                    better = True

    liars, trust = proven_liars(story), {}
    for shop in list(story.slips):
        start = 0 if shop in liars else STRANGER_LIMIT
        if shop != me:
            trust[shop] = max(reach.get(shop, 0), start)
    return trust


def still_free(me, story, but_not=None):
    """Our trust in each shop, minus what our owner already said yes to in deals with it that are still waiting.

    So a shop that never signs can tie up what we trust it with, and not a rupee more, however many deals it starts.
    """
    return {shop: max(0, rupees - story.waiting(me, shop, but_not)) for shop, rupees in trust_of(me, story).items()}


def weakest_link(me, ring, story, but_not=None):
    """The shop in this ring we have the least trust left for, and how much that is. `but_not` is the deal we are asking about."""
    free = still_free(me, story, but_not)
    shop = min((shop for shop in ring if shop != me), key=lambda shop: free.get(shop, 0))
    return shop, free.get(shop, 0)
