"""Trust: how it is earned, how it is lost, and why nobody else can take it from you. These tests use the real rule."""

import random

import pytest

import bills
import settle
import trust
from conftest import say_yes, state_of
from keys import Refused, load_key, public_half, sign, write_letter
from settings import STRANGER_LIMIT as START
from test_ring import STORY, approve_all, left
from town import FakeShop, finish_deal

pytestmark = pytest.mark.trust
RING = ["Meera", "Kaveri", "Balaji"]


@pytest.fixture
def agents(network):
    """The town of our story, with the same three old deals behind it."""
    agents = network.owe(*STORY, ("Meera", "Royal", 55_000), ("Royal", "Balaji", 58_000))
    finish_deal([agents[name] for name in RING], 20_000, "august")
    finish_deal([agents[name] for name in RING], 24_000, "october")
    finish_deal([agents["Royal"], agents["Balaji"]], 2_000, "november")
    return agents


def sees(agents, viewer):
    return trust.trust_of(viewer, agents[viewer].story())


def caught(agents):
    return [about for what, about in agents["Meera"].story().happened if what == "caught"]


def forged(signer, owes, owed, rupees=42_000):
    """A receipt on which `signer` wrote both signatures."""
    plain = bills.receipt_for("d1", rupees, {"id": "b1", "owes": owes, "owed": owed})
    return {**plain, "signatures": {shop: sign(signer.key, {"receipt": plain}) for shop in (owes, owed)}}


def hands_back(agent, given):
    """This agent answers everything honestly, except that it hands back `given` as if the job were done."""
    honest = agent.answer

    def answer(letter):
        if letter["body"]["question"] == "agree your bill":
            return write_letter(agent.key, agent.name, letter["from"], given)
        return honest(letter)

    agent.answer = answer


# Earning it

def test_a_shop_we_do_not_know_gets_a_small_start(network):
    assert network.owe(*STORY)["Meera"].find_ring()["rupees"] == START


def test_a_finished_deal_earns_exactly_what_it_cancelled(agents):
    assert sees(agents, "Meera") == {"Kaveri": 44_000, "Balaji": 44_000, "Royal": START}
    approve_all(agents, agents["Meera"].find_ring())
    assert sees(agents, "Meera") == {"Kaveri": 86_000, "Balaji": 86_000, "Royal": START}


def test_debt_turns_into_trust_rupee_for_rupee(agents):
    """The picture on our screen: on each side of the ring, debt plus trust is the same before and after."""
    def sides():
        debts, roads = left(agents), trust.roads(agents["Meera"].story())
        return [debts.get(pair, 0) + roads[frozenset(pair)] for pair in (("Meera", "Kaveri"), ("Kaveri", "Balaji"), ("Balaji", "Meera"))]

    before = sides()
    approve_all(agents, agents["Meera"].find_ring())
    assert sides() == before == [86_000, 89_000, 1_04_000]


def test_fake_shops_change_nothing(network, agents):
    before = [sees(agents, viewer) for viewer in RING]
    fakes = [FakeShop(f"Shop {n}", network.record_address) for n in range(40)]
    for fake in fakes:
        fake.owner.start()
    for n in range(0, 40, 4):
        finish_deal([agents["Royal"], *fakes[n:n + 4]], 90_000, f"fake-{n}")
    after = [{shop: rupees for shop, rupees in sees(agents, viewer).items() if not shop.startswith("Shop")} for viewer in RING]
    assert after == before


# Choosing with it

def test_more_money_through_a_newcomer_is_turned_down_and_the_owner_is_told_why(agents):
    deal = agents["Meera"].find_ring()
    assert deal["shops"] == RING and deal["rupees"] == 42_000
    diary = [entry["text"] for entry in agents["Meera"].diary]
    assert "Turned down ₹1,65,000 through Royal and Balaji: we trust Royal with only ₹2,000." in diary
    assert "Chose ₹1,26,000 through Kaveri and Balaji: we trust every shop in it with ₹42,000 or more." in diary


def test_a_ring_through_a_proven_liar_is_turned_down_and_never_chosen(agents):
    kaveri, balaji, meera = agents["Kaveri"], agents["Balaji"], agents["Meera"]
    lie = write_letter(kaveri.key, "Kaveri", "Balaji", {"receipts": [forged(kaveri, "Kaveri", "Balaji")]})
    balaji.tell_record("caught", {"letter": lie})
    agents["Royal"].owner.stop()  # so that the liar's ring is the only one
    with pytest.raises(Refused, match="no ring"):
        meera.find_ring()
    assert "Turned down ₹1,26,000 through Kaveri and Balaji: we trust Kaveri with only ₹0." in [entry["text"] for entry in meera.diary]


def test_a_newcomer_earns_more_by_finishing_small_deals(agents):
    amounts = []
    for _ in range(4):
        deal = agents["Meera"].find_ring()
        approve_all(agents, deal)
        amounts.append(deal["rupees"])
    assert amounts == [42_000, 2_000, 4_000, 8_000]


def test_a_newcomer_that_never_signs_ties_up_only_what_we_trust_it_with(agents):
    agents["Kaveri"].owner.stop()
    small = agents["Meera"].find_ring()
    assert small["shops"] == ["Meera", "Royal", "Balaji"] and small["rupees"] == START
    for name in ("Meera", "Balaji"):  # and Royal's owner stays silent
        agents[name].owner.say_yes(small)
    agents["Kaveri"].owner.start()
    good = agents["Meera"].find_ring()
    approve_all(agents, good)
    assert good["rupees"] == 42_000 and state_of(good, agents["Meera"]) == "done"


def test_many_small_deals_tie_up_no_more_than_one(agents):
    """Royal starts deal after deal and never says yes. Together they may not hold more than we trust Royal with."""
    meera, first = agents["Meera"], agents["Royal"].find_ring()
    assert first["rupees"] == START and "Meera" in first["shops"]
    say_yes(meera, first["id"])
    say_yes(agents["Balaji"], first["id"])
    with pytest.raises(Refused, match="no ring"):
        agents["Royal"].find_ring()
    assert any("₹2,000 is already waiting in other deals" in entry["text"] for agent in agents.values() for entry in agent.diary)

    second = {**first, "id": "second"}  # it can write one on the record by itself. Then our owner is told not to sign
    agents["Royal"].tell_record("deal", {"deal": second})
    with pytest.raises(Refused, match="₹2,000 is already waiting in other deals"):
        meera.advise("second")
    assert meera.find_ring()["rupees"] == 42_000  # and the good ring is still free


@pytest.mark.parametrize("shops", [["Meera", "Royal", *[f"Ghost{n}" for n in range(40)]], ["Meera", "Royal", "Ghost"], ["Meera", "Royal", "Royal"]])
def test_a_made_up_ring_is_never_chosen(agents, shops):
    agents["Royal"].answer = lambda letter: write_letter(agents["Royal"].key, "Royal", "Meera", {"rings": [{"shops": shops, "rupees": 55_000}]})
    assert agents["Meera"].find_ring()["shops"] == RING


def test_a_shop_whose_page_shows_another_limit_than_its_owner_signed_is_left_out(network, agents, monkeypatch):
    import server

    real = server.a2a_card
    monkeypatch.setattr(server, "a2a_card", lambda slip, can: real({**slip, "profile": {**slip["profile"], "may_cancel_up_to": 9 * 10**7}} if slip["profile"]["name"] == "Royal" else slip, can))
    agents["Meera"].find_ring()
    assert "Will not deal with Royal: its public profile is not the one its owner signed." in [entry["text"] for entry in agents["Meera"].diary]


# Losing it

@pytest.mark.parametrize("made_up", [
    lambda kaveri: forged(kaveri, "Kaveri", "Balaji"),
    lambda kaveri: {**forged(kaveri, "Kaveri", "Balaji"), "signatures": {}},
    lambda kaveri: forged(kaveri, "Kaveri", "Nobody"),
    lambda kaveri: {},
    lambda kaveri: "done, trust me",
    lambda kaveri: None,
])
def test_saying_done_without_the_signatures_costs_everything_with_everyone(agents, made_up):
    hands_back(agents["Kaveri"], {"receipts": [made_up(agents["Kaveri"])]})
    assert agents["Meera"].find_ring()["shops"] == ["Meera", "Royal", "Balaji"]
    assert caught(agents) == ["Kaveri"]
    assert sees(agents, "Meera") == {"Kaveri": 0, "Balaji": 44_000, "Royal": START}
    assert sees(agents, "Balaji") == {"Kaveri": 0, "Meera": 44_000, "Royal": START}


def test_a_shop_that_was_never_cheated_also_says_no(agents):
    honest, deal = agents["Kaveri"].answer, agents["Meera"].find_ring()
    hands_back(agents["Kaveri"], {"receipts": [forged(agents["Kaveri"], "Kaveri", "Balaji")]})
    agents["Meera"].find_ring()
    agents["Kaveri"].answer = honest
    with pytest.raises(Refused, match="we trust Kaveri with ₹0"):
        agents["Balaji"].advise(deal["id"])
    with pytest.raises(Refused, match="we trust Kaveri with ₹0"):
        bills.agree_round(agents["Kaveri"], ["Kaveri", "Balaji", "Meera"], 1, "d2")


@pytest.mark.parametrize("useless", [{}, {"receipts": []}, {"receipts": 5}, {"rings": []}, "no", None, 5])
def test_a_useless_answer_is_refused_but_costs_nothing(agents, useless):
    before = sees(agents, "Meera")
    hands_back(agents["Kaveri"], useless)
    assert agents["Meera"].find_ring()["shops"] != RING
    assert sees(agents, "Meera") == before and not caught(agents)


def test_real_receipts_for_another_deal_are_refused_but_cost_nothing(agents):
    """Everyone really signed for ₹1, so it is no lie. But Meera asked for ₹42,000, so it is no use either."""
    receipts = bills.agree_round(agents["Meera"], RING, 1, "other deal")
    hands_back(agents["Kaveri"], {"receipts": receipts})
    agents["Meera"].find_ring()
    assert any("not the receipts for this deal" in entry["text"] for entry in agents["Meera"].diary)
    assert sees(agents, "Meera")["Kaveri"] == 44_000 and not caught(agents)


def test_a_lie_under_another_name_gets_the_liar_nowhere(agents):
    """Kaveri signs its lie with its own key, but writes "Somebody" as the sender, so that nobody can be blamed."""
    kaveri, honest = agents["Kaveri"], agents["Kaveri"].answer

    def lie(letter):
        return write_letter(kaveri.key, "Somebody", letter["from"], {"receipts": [forged(kaveri, *pair) for pair in settle.pairs(RING)]})

    kaveri.answer = lambda letter: lie(letter) if letter["body"]["question"] == "agree your bill" else honest(letter)
    assert agents["Meera"].find_ring()["shops"] == ["Meera", "Royal", "Balaji"]
    assert any("says it is from Somebody, not from Kaveri" in entry["text"] for entry in agents["Meera"].diary)


# Nobody can take it from you

@pytest.mark.parametrize("says_from, given", [("Balaji", "x"), ("Balaji", {"x": 1}), ("Somebody", [{}])])
def test_a_cheat_cannot_make_the_shop_before_it_look_like_the_liar(agents, says_from, given):
    """Balaji hands honest Kaveri rubbish, and hopes that Kaveri passes it on to Meera under its own signature."""
    balaji, honest, before = agents["Balaji"], agents["Balaji"].answer, sees(agents, "Meera")

    def lie(letter):
        return write_letter(balaji.key, says_from, letter["from"], {"receipts": given})

    balaji.answer = lambda letter: lie(letter) if letter["body"]["question"] == "agree your bill" else honest(letter)
    with pytest.raises(Refused):
        agents["Meera"].find_ring()
    assert not caught(agents) and sees(agents, "Meera") == before


def test_a_letter_that_is_no_lie_proves_nothing(agents):
    kaveri, before = agents["Kaveri"], sees(agents, "Meera")
    real = bills.agree_round(agents["Meera"], RING, 42_000, "d1")
    honest = write_letter(kaveri.key, "Kaveri", "Meera", {"receipts": real})
    changed = {**honest, "body": {"receipts": [{**real[0], "rupees": 1}]}}
    not_his = write_letter(agents["Royal"].key, "Kaveri", "Meera", {"receipts": [forged(kaveri, "Kaveri", "Balaji")]})
    for letter in (honest, changed, not_his, write_letter(kaveri.key, "Kaveri", "Meera", {"we_say": 50_000})):
        with pytest.raises(Refused, match="does not prove a lie"):
            agents["Royal"].tell_record("caught", {"letter": letter})
    assert sees(agents, "Meera") == before


def test_the_one_who_asks_cannot_frame_the_one_who_answers(agents):
    """Royal hands Balaji a receipt that Royal never really signed, hoping Balaji hands it on as done."""
    royal, balaji = agents["Royal"], agents["Balaji"]
    plain = bills.receipt_for("d1", 1, bills.agree_with(royal, "Balaji"))
    bad = {**plain, "signatures": {"Royal": sign(balaji.key, {"receipt": plain})[::-1]}}
    with pytest.raises(Refused, match="did not sign its receipt"):
        royal.ask("Balaji", {"question": "agree your bill", "ring": ["Meera", "Royal", "Balaji"], "receipt": bad})


def test_a_bribed_friend_cannot_bring_a_caught_liar_back(agents):
    """Balaji, whom everybody trusts, signs a big new deal with Kaveri after Kaveri was caught."""
    meera, kaveri = agents["Meera"], agents["Kaveri"]
    proof = write_letter(kaveri.key, "Kaveri", "Meera", {"receipts": [forged(kaveri, "Kaveri", "Balaji")]})
    meera.tell_record("caught", {"letter": proof})
    finish_deal([agents["Balaji"], kaveri], 90_000, "a favour")
    assert sees(agents, "Meera")["Kaveri"] == sees(agents, "Balaji")["Kaveri"] == sees(agents, "Royal")["Kaveri"] == 0
    assert "Kaveri" not in agents["Meera"].find_ring()["shops"]
    with pytest.raises(Refused, match="already on the record"):
        meera.tell_record("caught", {"letter": proof})


@pytest.mark.parametrize("liar", ["Kaveri", "Balaji", "Royal"])
def test_the_shop_that_handed_it_over_is_blamed_and_nobody_else(network, liar):
    agents = network.owe(("Meera", "Kaveri", 900), ("Kaveri", "Balaji", 900), ("Balaji", "Royal", 900), ("Royal", "Meera", 900))
    finish_deal([agents[name] for name in ("Meera", "Kaveri", "Balaji", "Royal")], 5_000, "old")
    hands_back(agents[liar], {"receipts": [forged(agents[liar], "Royal", "Meera", 900)]})
    with pytest.raises(Refused):
        agents["Meera"].find_ring()
    assert caught(agents) == [liar]


def test_a_new_key_does_not_hide_an_old_lie_and_does_not_make_honest_receipts_look_forged(network, agents):
    kaveri, meera = agents["Kaveri"], agents["Meera"]
    honest = write_letter(kaveri.key, "Kaveri", "Meera", {"receipts": bills.agree_round(meera, RING, 42_000, "d1")})
    lie = write_letter(kaveri.key, "Kaveri", "Meera", {"receipts": [forged(kaveri, "Kaveri", "Balaji")]})
    for agent in (kaveri, meera):
        agent.owner.agent_key = public_half(load_key(network.folder / f"new-{agent.name}.key"))
        agent.owner.start()
    story = agents["Balaji"].story()
    assert story.lie_in(honest) is None
    assert "without both real signatures" in story.lie_in(lie)


# Receipts give nothing away

def test_a_shop_that_owes_one_rupee_cannot_use_a_made_up_ring_to_learn_a_bill(network):
    agents = network.owe(*STORY, ("Nosy", "Kaveri", 1))
    nosy = agents["Nosy"]
    bill = bills.agree_with(nosy, "Kaveri")
    for rupees in (45_000, 2):
        plain = bills.receipt_for("d1", rupees, bill)
        signed = {**plain, "signatures": {"Nosy": sign(nosy.key, {"receipt": plain})}}
        with pytest.raises(Refused, match="does not fit our bill"):
            nosy.ask("Kaveri", {"question": "agree your bill", "ring": ["Balaji", "Nosy", "Kaveri"], "receipt": signed})


# The rule itself

def test_everyone_in_a_ring_works_out_the_same_limit(monkeypatch):
    class Quiet:
        happened, slips = [], list("ABCDEFGH")
        waiting = staticmethod(lambda me, shop, but_not: 0)

    for seed in range(300):
        dice, width = random.Random(seed), {}
        for _ in range(dice.randint(0, 14)):
            width[frozenset(dice.sample(Quiet.slips, 2))] = dice.randint(1, 90) * 1000
        monkeypatch.setattr(trust, "roads", lambda story, width=width: width)
        ring = dice.sample(Quiet.slips, dice.randint(2, 5))
        assert len({trust.weakest_link(me, ring, Quiet)[1] for me in ring}) == 1
