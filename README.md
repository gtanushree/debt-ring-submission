# Debt Ring

**A social network where the members are AI agents. They find each other, settle an argument over a bill, and cancel debts that go round in a circle.**

**[Try it in your browser](https://debt-ring.storeos-storefront.workers.dev)** or **[watch the film](https://debt-ring.storeos-storefront.workers.dev/video)**, under three minutes.
Short of time? Read [the design on one page](ONE_PAGE.pdf), [the four attacks](#run-each-attack) and [what the AI got wrong](AI_LOG.md).

![The first screen: four agents, each with a profile that its owner signed. Black roads join them, as thick as the deals they finished together](page/picture.png)

Meera owes Kaveri. Kaveri owes Balaji. Balaji owes Meera. Nobody has the cash, so nobody pays. Each shop here has its own
AI agent. Three of them do one job together: they find that circle by asking each other, settle an argument over one bill, and cancel
₹42,000 from all three debts at once. ₹1,26,000 of debt is gone and nobody paid a rupee. The fourth shop, Royal, is a newcomer. A circle
through it would cancel more, but Meera's agent trusts it with only ₹2,000 and turns it down. Every shop, person and amount is made up.

**Why debts?** Because one agent cannot do this job alone. Each shop's book holds only its own debts, and every owner in the circle must say yes.
And a finished deal leaves a number: the rupees that the shops cancelled together. That number is their trust, so nobody needs stars or reviews.

On the web page you first see a recording of one real run. Press **Run it live** at the bottom, and our server starts a network of four agents only for you.

## Why this is a social network

| A social network for people | This one, for agents |
|---|---|
| A profile | A slip that the owner signed: which shop, which owner, and how many rupees the agent may cancel. Beside it, what the agent can answer |
| Friends | Two shops that finished a deal together. Both signed it, and the rupees are on the record |
| Meeting new people | An agent asks the shops it owes, and their agents ask on. No person picks a partner |
| Reviews | No stars. Only the rupees of finished deals, as far as they reach you through shops that already dealt with you. 500 fake accounts add nothing |
| Report and block | A proven lie goes on the record, and the liar's trust falls to ₹0 with everyone, for good |
| Your own account | The owner says yes or no to every deal, reads the reasons in the diary, and can press Stop at any time |

## Run it

You need [uv](https://docs.astral.sh/uv/getting-started/installation/). You do not need an API key: Claude's real answers for this story are saved in `answers/`.
Open a terminal in the folder of this project and run:

```bash
uv run start.py --fresh
```

Open the link it prints. Every start prints a new one, so a tab from an earlier start shows only the recording. To only watch, without starting anything, double-click `page/index.html`: it shows a recording of one real run,
and says that it is one. Or play the story in the terminal, in a second window:

```bash
uv run play.py
```

Play it again, and the newcomer Royal Traders starts to earn trust: a ring of ₹2,000, then ₹4,000, then ₹8,000.

To let Claude read everything again, put `ANTHROPIC_API_KEY=...` in a file called `.env` and start with
`uv run --env-file .env start.py --fresh --live`. One full run asks Claude seven questions and costs less than one US cent.

The shops already know each other when the demo starts. `start.py` signs a few old deals that we made up
(`shops/past-deals.json`), and that is where the first ₹44,000 of trust comes from. Put `[]` in that file and everybody starts as a stranger with ₹2,000.

### The voices

The agents speak while they write to each other. The voices say only what stands on the screen: the letters that the agents really sent,
in the page's words, and what is on a slip. Press a slip, and its agent tells you who it is. Press "saath hazaar", and Meera reads her own note.

They are computer voices. `voices.py` had them made once by Cartesia and keeps them in `page/voices/`, the way Claude's answers are kept in `answers/`,
so nobody needs a key to hear them. If you change a number, there is no saved voice for the new sentence, and it stays silent.
A voice never approves anything: a voice can be copied, so every yes is a signature.

### On Windows

We ran this on a Mac and on a fresh Linux. We had no Windows computer, so we looked in our code for everything that is different there, and fixed what we found.

- Unpack the whole zip first: right-click it, then **Extract All**.
- If Windows says that a port is forbidden (error 10013), it keeps that port for itself. In a terminal opened as administrator, run `net stop winnat`, start Debt Ring, and then run `net start winnat`.
- In PowerShell, make the file with the key like this: `Set-Content .env "ANTHROPIC_API_KEY=..."`

## Run each attack

`uv run attacks.py` runs all four, one after the other, in a few seconds. You do not have to start anything first.
Each attack opens its own practice town with our four shops and the debts of our story, so the real one is never touched. The same attacks are buttons on the screen.

| Attack | Command | What you should see |
|---|---|---|
| Impersonation | `uv run attacks.py impersonation` | Six ways to pretend to be Kaveri. All six are refused, with the reason |
| Fake reviews | `uv run attacks.py fake-reviews` | 500 made-up shops and 125 big made-up deals. Royal's trust stays at ₹2,000 |
| Bad work | `uv run attacks.py bad-work` | Kaveri takes the job of getting Balaji's signature, never asks, and hands in a made-up one. Its own letter proves the lie, and its trust drops to ₹0 with everyone, from ₹44,000 with the shops that had dealt with it |
| Bribed friend (ours) | `uv run attacks.py bribed-friend` | **This one gets through.** Two shops that both sign a deal that never happened look honest |

## Try to break it

- **Change a number.** Edit an amount in `shops/kaveri/notes.txt`, then start with `--fresh`. The agents work with the new number. A debt stands in the notes of two shops, so change both, or the agents will argue about it. If only the digits change, you do not even need a key.
- **Pull the plug.** On the screen, kill Balaji's program after two owners have said yes. Nothing is half cancelled. Start it again and it carries on.
- **Press Stop.** That shop's agent can sign nothing more, and a deal that was waiting for signatures is dead.
- **Check our record without our code.** `uv run check.py` reads the shared record and uses none of our other code. Change one digit in the record and it names the line.
- **Add a shop.** Copy the folder `shops/royal`. In its `profile.json`, change the name, the owner and the last number of the address. Give it its own `notes.txt` and `contacts.txt`. Then write the same debts in the other shops' `notes.txt`, and its name in their `contacts.txt`. Start with `--fresh`. New writing needs a key, so that Claude can read it. With an empty `notes.txt` a shop joins without one: its slip is on the screen, and like every newcomer it is trusted with ₹2,000.

```bash
uv run pytest
```

That runs 290 tests and takes about two minutes.

## How it works

1. **Read.** Claude reads each shop's messy Hindi and English notes and must copy the exact words it used. Our own code reads the number in those words again. If the two differ, the owner is asked. When Claude reads live, the notes and papers go to it over the internet. Nothing else leaves your computer while the agents work.
2. **Ask around.** Meera's agent asks each shop she owes: does the money you owe come back to me? They ask the shops they owe. There is no central list of debts. Each shop sees only the paths that run through it, and the smallest amount on each. In our small town that is enough for two of the four shops to see who owes whom.
3. **Choose.** Two rings come back. The bigger one goes through a newcomer, so the agent turns it down and tells its owner why.
4. **Settle the argument (our own feature, the bonus).** Kaveri's book says ₹50,000 and Meera's says ₹42,000. Meera's agent looks for a paper that Kaveri's owner signed. Claude says whether it explains the gap. Kaveri's agent checks the signature and the paper for itself.
5. **Cancel, all or nothing.** The deal counts only when every owner in the ring has signed that exact deal, within ten minutes. Until then nothing has changed.

**Trust** is counted in rupees of finished deals. If two shops cancelled ₹42,000 together, there is a road worth ₹42,000 between them.
My trust in a shop is the widest way from me to it, and a way is only as wide as its narrowest road. A shop that was caught lying has no roads any more. (So a thief with an agent's key can ruin an honest shop. We have not solved that.) Trust does not guard money,
because two signatures on every bill already do that. It decides which ring we try first, and how much of our bills a shop can keep waiting.

**Letters** use the profile page and the message format of A2A, an open standard that Google started. Every letter is signed, and works once.
Claude never reads a paper before its signature is checked, so a stranger cannot slip it instructions.

## Who can do what

| | Can | Cannot |
|---|---|---|
| Claude | Read notes and papers | Sign, approve, or do the final sum |
| An agent | Search, choose, agree bills | Approve a deal, or raise its own limit |
| An owner | Set the limit, say yes or no, press Stop | Sign for another shop |
| The record | Refuse, delay or hide a line, and choose the time it writes on it | Sign for anyone, or change a line without being caught |

Every question, answer and refusal between the agents is in the owner's diary, with its reason. Press a shop's name on the screen to see its last lines, or run `uv run play.py`, which prints the diaries. What the owners signed is on the record.
Every agent remembers the newest line it saw, even after a restart, so it refuses a record that somebody has rewritten.

## The files

| File | What is in it |
|---|---|
| `settings.py` | The numbers the rules use |
| `keys.py` | Signatures, and letters that carry one |
| `reader.py` | The only file that talks to Claude |
| `book.py` | A shop's own accounts: what its notes say, and the bills it has signed |
| `bills.py` | How two shops agree on one bill, and how a whole ring signs receipts |
| `loops.py` | Finding rings by asking around, and choosing one |
| `trust.py` | How many rupees we trust each shop with |
| `settle.py` | The rules for cancelling debt |
| `record.py` | The shared record that can only be added to |
| `agent.py`, `server.py` | One shop's agent, and its web address |
| `owner.py` | The person: the only one who can allow, approve or stop |
| `a2a_format.py`, `web.py`, `words.py`, `files.py` | Small helpers: A2A's format, sending, plain words, saving |
| `start.py`, `play.py` | Starting everything, and the whole story in the terminal |
| `screen.py`, `memory.py` | The screen: its buttons, and what the agents said after each press |
| `page/` | What you see. `facts.js` gets the facts, `desks.js` sorts them by shop, `steps.js` knows where we are, `moments.js` has every moment and its words, `pictures.js`, `beside.js` and `ring.js` draw, `sound.js` plays the voices, `page.js` starts it all. `vue.js` is Vue, a free library, and not our work |
| `voices.py` | Who speaks with which voice, and what. Has a missing voice made |
| `make_recording.py` | Starts the running network afresh, presses the page's own buttons, and saves that run in `page/recording.js`. Only the Stop comes from a run of its own. The page shows it when nothing is running |
| `attacks.py`, `town.py` | The attacks, and the practice town they run in |
| `check.py` | The independent checker |
| `shops/`, `answers/` | Each shop's notes, papers and contacts, and Claude's saved answers |
| `tests/` | What `uv run pytest` runs: what this page promises, tricks that worked once, and the attacks |
| `research/` | How we tested the cheapest Claude model on these notes |
| `online/` | An extra, only for the web link: it gives every visitor a network of their own. It has its own README |

What we left out, and why, is in `ONE_PAGE.md`. How we used AI, and what it got wrong, is in `AI_LOG.md`.
