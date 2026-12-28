"""The voices of the agents: only what stands on the screen, kept as files. Nobody needs a key or the internet to hear them, nor to run this."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import files
import voices
from settings import in_rupees

PROJECT = Path(voices.__file__).parent


def script(name):
    """What a page file such as recording.js holds: everything between its first and its last bracket."""
    text = (PROJECT / "page" / name).read_text(encoding="utf-8")
    return json.loads(text[text.index("{") : text.rindex("}") + 1])


RUN, LIST = script("recording.js"), script("voices/list.js")
DESKS = RUN["moments"][0]["desks"]


def first(shop):
    return shop.split()[0]


def words_of(letter):
    """The words that the page shows for this letter. `sayLetter` in page/desks.js does the same."""
    body, bill = letter["body"], letter["body"].get("bill", {})
    if "path" in body:
        return f"Does the money you owe come back to {'me' if letter['from'] == body['path'][0] else first(body['path'][0])}?"
    if body.get("rings"):
        return way_back(body["rings"][0], letter["from"])
    if "we_say" in body:
        return f"No. Our book says {in_rupees(body['we_say'])}."
    if "paper" in body:
        return f"Here is the note your owner signed. {in_rupees(bill['rupees'])} is right."
    if bill and "question" in body:
        return f"We owe you {in_rupees(bill['rupees'])}. Will you sign that?"
    return f"Signed. {first(bill['owes'])} owes {first(bill['owed'])} {in_rupees(bill['rupees'])}." if bill else "another letter"


def way_back(ring, writer):
    """The last shop in a ring owes the first one, so it closes the circle. Every other shop passes the answer on."""
    shops = ring["shops"]
    if writer == shops[-1]:
        return f"Yes. We owe {first(shops[0])}. The circle is closed."
    return f"Yes, through {first(shops[shops.index(writer) + 1])}. {in_rupees(ring['rupees'])} could come off every bill."


def test_an_agent_says_only_letters_that_it_sent_itself():
    written = {(entry["letter"]["from"], words_of(entry["letter"])) for diary in RUN["diary"].values() for entry in diary if entry.get("letter")}
    spoken = {(who, sentence) for who in voices.SAYS if who != "Meera" for sentence in voices.SAYS[who]}
    assert len(spoken) == 8 and spoken <= written


def test_the_shopkeeper_says_a_line_from_her_own_notes():
    assert voices.SAYS["Meera"][0] in DESKS["meera"]["notes"]


def test_every_agent_with_a_voice_introduces_itself_with_what_is_on_its_slip():
    for desk in [desk for desk in DESKS.values() if desk["shop"] in voices.CAST]:
        shop, owner, limit = desk["shop"], desk["profile"]["owner"], in_rupees(desk["profile"]["may_cancel_up_to"])
        assert f"{shop}: I am the agent of {shop}. I work for {owner}. I may cancel up to {limit}, and only if {owner} says yes." in LIST


def test_the_page_writes_the_same_words():
    """The page looks for a voice by its exact words. Whoever changes a sentence there must change it in voices.py too, or nobody speaks."""
    page = "".join(file.read_text(encoding="utf-8") for file in (PROJECT / "page").glob("*.js") if file.name != "recording.js")
    names = [name for desk in DESKS.values() for name in (desk["shop"], first(desk["shop"]), desk["profile"]["owner"])]
    between = re.compile("₹[0-9,]+|" + "|".join(sorted(names, key=len, reverse=True)))  # what is left are the words round the names and amounts
    for said in LIST:
        who, sentence = said.split(": ", 1)
        assert who == "Meera" or all(words in page for words in between.split(sentence.replace(" me?", " ")))


def test_every_sentence_has_its_file():
    assert {f"{who}: {sentence}" for who in voices.SAYS for sentence in voices.SAYS[who]} < set(LIST)
    for voice in LIST.values():
        file = PROJECT / "page" / voice["file"]
        assert file.read_bytes()[:3] == b"ID3" and voice["seconds"] == round(file.stat().st_size / 8_000, 2) > 1


@pytest.mark.parametrize("amount, spoken", [
    ("₹7", "seven rupees"),
    ("₹700", "seven hundred rupees"),
    ("₹1,000", "one thousand rupees"),
    ("₹8,000", "eight thousand rupees"),
    ("₹42,000", "forty-two thousand rupees"),
    ("₹42,500", "forty-two thousand five hundred rupees"),
    ("₹1,00,000", "one lakh rupees"),
    ("₹1,26,000", "one lakh twenty-six thousand rupees"),
    ("₹2,75,300", "two lakh seventy-five thousand three hundred rupees"),
    ("₹10,00,000", "ten lakh rupees"),
    ("₹1,20,40,315", "one crore twenty lakh forty thousand three hundred fifteen rupees"),
])
def test_amounts_are_spoken_as_in_india(amount, spoken):
    assert voices.aloud(f"No. Our book says {amount}.") == f"No. Our book says {spoken}."


@pytest.fixture
def copy(tmp_path):
    """voices.py with the saved voices, and with the shops as they are in the recorded run."""
    shutil.copytree(PROJECT / "page/voices", tmp_path / "page/voices")
    for name in ("voices.py", "settings.py"):
        shutil.copy(PROJECT / name, tmp_path)
    for folder, desk in DESKS.items():
        files.save(tmp_path / "shops" / folder / "profile.json", desk["profile"])
    return tmp_path


def list_in(folder):
    text = (folder / "page/voices/list.js").read_text(encoding="utf-8")
    return json.loads(text[text.index("{") : text.rindex("}") + 1])


def run(folder):
    done = subprocess.run([sys.executable, "voices.py"], cwd=folder, env={**os.environ, "CARTESIA_API_KEY": ""}, capture_output=True, encoding="utf-8")
    return done.stdout + done.stderr


def test_nothing_is_missing_in_the_list(copy):
    (copy / "page/voices/list.js").unlink()
    assert run(copy).startswith("0 new voices. ")
    assert list_in(copy).items() <= LIST.items()


def test_a_sentence_that_is_already_in_the_list_stays(copy):
    """Royal's words are no longer asked for, as after a change of its limit. The recording still says them, so they must stay."""
    before = list_in(copy)
    shutil.rmtree(copy / "shops/royal")
    assert run(copy) == f"0 new voices. All {len(LIST)} sentences can be heard now.\n"
    assert list_in(copy) == before


def test_a_shop_that_is_not_in_the_cast_is_silent(copy):
    program = copy / "voices.py"
    program.write_text(program.read_text(encoding="utf-8").replace('"Royal Traders": ', '"Nobody": '), encoding="utf-8")
    run(copy)
    assert {said.split(": ")[0] for said in list_in(copy)} == {said.split(": ")[0] for said in LIST} - {"Royal Traders"}


def test_another_voice_needs_new_files_for_that_agent_only_and_without_a_key_nothing_is_lost(copy):
    program, saved = copy / "voices.py", {file: file.read_bytes() for file in (copy / "page/voices").iterdir()}
    program.write_text(program.read_text(encoding="utf-8").replace(voices.CAST["Kaveri Fabrics"], "another-voice"), encoding="utf-8")
    kaveri = sum(said.startswith("Kaveri Fabrics: ") for said in LIST)
    assert run(copy) == f"There is no CARTESIA_API_KEY in .env, so nothing new can be spoken (missing: {kaveri}), but every voice that is already saved still works.\n"
    assert {file: file.read_bytes() for file in (copy / "page/voices").iterdir()} == saved
