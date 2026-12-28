# Debt Ring

**Settle the argument, then cancel the debt.**

**[Try it in your browser](https://debt-ring.storeos-storefront.workers.dev)** or **[watch the film](https://debt-ring.storeos-storefront.workers.dev/video)**, under three minutes.

![The screen after all three owners said yes: ₹1,26,000 of debt is gone](page/picture.png)

Meera owes Kaveri. Kaveri owes Balaji. Balaji owes Meera. Nobody has the cash, so nobody pays. Each shop here has its own
AI agent. The agents find that circle by asking each other, settle an argument over one bill, and cancel ₹42,000 from all
three debts at once. ₹1,26,000 of debt is gone and nobody paid a rupee. Every shop, person and amount is made up.

## Run it

You need [uv](https://docs.astral.sh/uv/getting-started/installation/). You do not need an API key: Claude's real answers for this story are saved in `answers/`.

```bash
uv run start.py --fresh
```

Open the link it prints. To only watch, without starting anything, double-click `page/index.html`: it shows a recording of one real run,
and says that it is one. Or play the story in the terminal, in a second window:

```bash
uv run play.py
```

Play it again, and the newcomer Royal Traders starts to earn trust: a ring of ₹2,000, then ₹4,000, then ₹8,000.

To let Claude read everything again, put `ANTHROPIC_API_KEY=...` in a file called `.env` and start with
`uv run --env-file .env start.py --fresh --live`. One full run asks Claude seven questions and costs less than one US cent.

The shops already know each other when the demo starts. `start.py` signs a few old deals that we made up
(`shops/past-deals.json`), and that is where the first ₹44,000 of trust comes from. Put `[]` in that file and everybody starts as a stranger with ₹2,000.

### On Windows

We ran this on a Mac and on a fresh Linux. We had no Windows computer, so we looked in our code for everything that is different there, and fixed what we found.

- Unpack the whole zip first: right-click it, then **Extract All**.
- If Windows says that a port is forbidden (error 10013), it keeps that port for itself. In a terminal opened as administrator, run `net stop winnat`, start Debt Ring, and then run `net start winnat`.
- In PowerShell, make the file with the key like this: `Set-Content .env "ANTHROPIC_API_KEY=..."`

## Run each attack

Each attack opens its own practice town with the same shops and debts, so the real one is never touched. The same attacks are buttons on the screen.

| Attack | Command | What you should see |
|---|---|---|
| Impersonation | `uv run attacks.py impersonation` | Six ways to pretend to be Kaveri. All six are refused, with the reason |
| Fake reviews | `uv run attacks.py fake-reviews` | 500 made-up shops and 125 big made-up deals. Royal's trust stays at ₹2,000 |
| Bad work | `uv run attacks.py bad-work` | Kaveri says a job is done that it never did. Its own letter proves the lie, and its trust drops to ₹0 with everyone, from ₹44,000 with the shops that had dealt with it |
| Bribed friend (ours) | `uv run attacks.py bribed-friend` | **This one gets through.** Two shops that both sign a deal that never happened look honest |

## Try to break it

- **Change a number.** Edit an amount in `shops/kaveri/notes.txt`, then start with `--fresh`. The agents work with the new number. If only the digits change, you do not even need a key.
- **Pull the plug.** On the screen, kill Balaji's program after two owners have said yes. Nothing is half cancelled. Start it again and it carries on.
- **Press Stop.** That shop's agent can sign nothing more, and a deal that was waiting for signatures is dead.
- **Check our record without our code.** `uv run check.py` reads the shared record and uses none of our other files. Change one digit in the record and it names the line.
- **Add a shop.** Copy the folder `shops/royal`. Give it a new name, owner and port in `profile.json`, and its own `notes.txt` and `contacts.txt`. Then write the same debts in the other shops' `notes.txt`, and its name in their `contacts.txt`. Start with `--fresh`. New writing needs a key, so that Claude can read it.

```bash
uv run pytest
```

That runs 257 tests and takes about a minute and a half.

## How it works

1. **Read.** Claude reads each shop's messy Hindi and English notes and must copy the exact words it used. Our own code reads the number in those words again. If the two differ, the owner is asked.
2. **Ask around.** Meera's agent asks each shop she owes: does the money you owe come back to me? They ask the shops they owe. There is no central list of debts. Each shop sees only the paths that run through it, and the smallest amount on each. In our small town that is enough for two of the four shops to see who owes whom.
3. **Choose.** Two rings come back. The bigger one goes through a newcomer, so the agent turns it down and tells its owner why.
4. **Settle the argument.** Kaveri's book says ₹50,000 and Meera's says ₹42,000. Meera's agent looks for a paper that Kaveri's owner signed. Claude says whether it explains the gap. Kaveri's agent checks the signature and the paper for itself.
5. **Cancel, all or nothing.** The deal counts only when every owner in the ring has signed that exact deal, within ten minutes. Until then nothing has changed.

**Trust** is counted in rupees of finished deals. If two shops cancelled ₹42,000 together, there is a road worth ₹42,000 between them.
My trust in a shop is the widest way from me to it, and a way is only as wide as its narrowest road. Trust does not guard money,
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

Every question, answer and refusal between the agents is in the owner's diary, with its reason. What the owners signed is on the record.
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
| `screen.py`, `memory.py`, `page/` | The screen: its buttons, what the agents said after each press, and what you see |
| `make_recording.py` | Presses the page's own buttons and saves the run that the page shows when nothing is running |
| `attacks.py`, `town.py` | The attacks, and the practice town they run in |
| `check.py` | The independent checker |
| `shops/`, `answers/` | Each shop's notes, papers and contacts, and Claude's saved answers |
| `research/` | How we tested the cheapest Claude model on these notes |

What we left out, and why, is in `ONE_PAGE.md`. How we used AI, and what it got wrong, is in `AI_LOG.md`.
