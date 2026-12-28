"""The voices of the agents. Cartesia speaks each sentence once, and we keep it. `uv run --env-file .env voices.py` makes what is missing."""

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import httpx

from settings import in_rupees

CAST = {  # who speaks with which voice, by its id on play.cartesia.ai. A shop that is not here is silent
    "Meera Garments": "a81fccdc-5595-4dfc-ae76-4de6a515b8a2",  # Meera
    "Kaveri Fabrics": "6303e5fb-a0a7-48f9-bb1a-dd42c216dc5d",  # Sagar
    "Balaji Packaging": "32b0f12b-67c3-421d-8850-b46c019ced91",  # Anika
    "Royal Traders": "205fc552-2cce-4307-baa1-598b9dc3dd01",  # Rehan
    "Meera": "56e35e2d-6eb6-4226-ab8b-9776515a7094",  # Kavita. This is the shopkeeper herself, and not her agent
}
# The voices say only what stands on the screen: letters that the agents really sent, in the page's words, and what is on a slip.
# The last line is Meera's own, from her notes. The words of a letter are made by sayLetter in page/desks.js.
SAYS = {
    "Meera Garments": ["Does the money you owe come back to me?", "We owe you ₹42,000. Will you sign that?", "Here is the note your owner signed. ₹42,000 is right."],
    "Kaveri Fabrics": ["Does the money you owe come back to Meera?", "Yes, through Balaji. ₹42,000 could come off every bill.", "No. Our book says ₹50,000.", "Signed. Meera owes Kaveri ₹42,000."],
    "Balaji Packaging": ["Yes. We owe Meera. The circle is closed."],
    "Meera": ["balaji ko uniforms diye, saath hazaar. bola agle mahine dega"],
}
IN_HINDI = {SAYS["Meera"][0]: "बालाजी को यूनिफ़ॉर्म दिए, साठ हज़ार। बोला अगले महीने देगा।"}  # spelled like this, it is surely sixty thousand
VOICES = Path("page/voices")
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "- - twenty thirty forty fifty sixty seventy eighty ninety".split()


def in_words(number):
    """126000 is "one lakh twenty-six thousand", as people in India say it."""
    for size, name in ((1_00_00_000, "crore"), (1_00_000, "lakh"), (1_000, "thousand"), (100, "hundred")):
        if number >= size:
            return f"{in_words(number // size)} {name} {in_words(number % size)}".removesuffix(" zero")
    return ONES[number] if number < 20 else f"{TENS[number // 10]}-{ONES[number % 10]}".removesuffix("-zero")


def aloud(sentence):
    """The words as they are spoken, with ₹42,000 as "forty-two thousand rupees"."""
    if sentence in IN_HINDI:
        return IN_HINDI[sentence]
    return re.sub(r"₹([\d,]*\d)", lambda found: in_words(int(found[1].replace(",", ""))) + " rupees", sentence)


def file_for(who, sentence):
    """The name of a file comes from the voice and the words. So for a new voice only new files are made, and the old ones stay."""
    mark = hashlib.sha256((CAST[who] + aloud(sentence)).encode()).hexdigest()[:8]
    return VOICES / f"{who.lower().replace(' ', '-')}-{mark}.mp3"


def sentences():
    """Who says what, and in which file. Every agent also introduces itself, with what is on its slip."""
    said = [(who, sentence) for who in SAYS for sentence in SAYS[who]]
    for file in sorted(Path("shops").glob("*/profile.json")):
        slip = json.loads(file.read_text(encoding="utf-8"))
        name, owner, limit = slip["name"], slip["owner"], in_rupees(slip["may_cancel_up_to"])
        said.append((name, f"I am the agent of {name}. I work for {owner}. I may cancel up to {limit}, and only if {owner} says yes."))
    return {(who, sentence): file_for(who, sentence) for who, sentence in said if who in CAST}


def already_in(list_js):
    """What the list says now. It stays, because the recording still needs its sentences when a shop has a new limit. Who is not in CAST is silent."""
    if not list_js.exists():
        return {}
    text = list_js.read_text(encoding="utf-8")
    voices = json.loads(text[text.index("{") : text.rindex("}") + 1])
    return {said: voice for said, voice in voices.items() if said.split(": ")[0] in CAST}


def speak(who, sentence):
    """Cartesia speaks. Then ffmpeg cuts the silence at both ends, hurries a little, and makes every voice equally loud.
    To hear a change in here, delete the mp3 files first, because a file that is there is never made again."""
    speed, hurry = (0.85, 1) if sentence.endswith("?") else (1.3, 1.15)  # how fast Cartesia speaks, and how much ffmpeg adds. A question gets more time
    wish = {
        "model_id": "sonic-3.6-2026-08-27",
        "voice": {"mode": "id", "id": CAST[who]},
        "transcript": aloud(sentence),
        "language": "hi" if sentence in IN_HINDI else "en",
        "generation_config": {"speed": speed},
        "output_format": {"container": "mp3", "sample_rate": 48_000, "bit_rate": 128_000},
    }
    headers = {"X-API-Key": os.environ["CARTESIA_API_KEY"], "Cartesia-Version": "2026-08-14"}
    sound = httpx.post("https://api.cartesia.ai/tts/bytes", headers=headers, json=wish, timeout=60).raise_for_status().content
    cut = "silenceremove=1:0:-45dB:start_silence=0.04,areverse"  # cuts the start and turns the sound round. Twice, and the end is cut too
    tool = f"ffmpeg -v error -i - -af {cut},{cut},atempo={hurry},loudnorm=I=-18:TP=-1 -ar 48000 -b:a 64k -f mp3 -"
    return subprocess.run(tool.split(), input=sound, stdout=subprocess.PIPE, check=True).stdout


if __name__ == "__main__":
    wanted = sentences()
    missing = [one for one, file in wanted.items() if not file.exists()]
    if missing and not os.environ.get("CARTESIA_API_KEY"):
        raise SystemExit(f"There is no CARTESIA_API_KEY in .env, so nothing new can be spoken (missing: {len(missing)}), but every voice that is already saved still works.")
    try:
        for one in missing:
            wanted[one].write_bytes(speak(*one))
    except (httpx.HTTPError, OSError, subprocess.SubprocessError) as problem:
        raise SystemExit(f"Making a voice needs the internet, a good key and ffmpeg ({type(problem).__name__}), but every voice that is already saved still works.") from None
    list_js = VOICES / "list.js"
    voices = already_in(list_js)
    for (who, sentence), file in wanted.items():
        voices[f"{who}: {sentence}"] = {"file": f"voices/{file.name}", "seconds": round(file.stat().st_size / 8_000, 2)}  # 64k is 8,000 bytes a second
    list_js.write_text(f"const VOICES = {json.dumps(voices, indent=2, ensure_ascii=False)};\n", encoding="utf-8")
    print(f"{len(missing)} new voices. All {len(voices)} sentences can be heard now.")
