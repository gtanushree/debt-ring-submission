# AI log

Claude Code wrote most of the code and the tests. We chose the idea, the tools, the model and the design. The agents use Claude Haiku 5.5
while they run. This log lists what the AI got wrong, and what we did about it.

## Choosing and planning

| What AI was used for | What it got wrong | What we did |
|---|---|---|
| First ideas | Suggested an education task, because Dumroo is an education company | Rejected. We wanted a job that one agent cannot do alone |
| Comparing ideas | Ranked "Swap Ring" (swapping kidney donors) first, and said nobody had built it. Then it found academic projects that had | We chose Debt Ring, because its claims are easier to check |
| Choosing tools | Suggested agent frameworks, Google's A2A kit and three more libraries, without asking whether we could explain them | Our rule: if we cannot explain a tool in two sentences, we do not use it |
| Choosing the model | Suggested the most expensive one | We asked for the cheapest that works, and tested it on our own notes (below) |
| Choosing the design | Recommended another one of its three designs | We picked "One heavy ring" and asked for a much stronger version |

## The AI inside our agents

`research/how_well_haiku_reads.py` asks Haiku ten times about every note and paper. The answers are in `research/how_well_haiku_reads.json`.

| Task | Result | What we did |
|---|---|---|
| Find the 11 lines about other shops, and who owes whom | 110 of 110 right | Used it |
| Read the amount in 10 of those lines | 100 of 100 right | Used it |
| Read "saath hazaar" (60,000) | **Wrong 9 times out of 10**: 7,000 eight times, 70,000 once | Our own code reads every number again. When the two differ, the owner is asked. That is the first thing you see in the demo |
| Say whether a paper explains the ₹8,000 gap | 20 of 20 right | Used it, but our code checks the signature first and does the sum itself |

## The code the AI wrote

Before the final build we asked four AI reviewers, who had never seen the project, to break it. These are the worst things they found in
code that the AI had written, tested and called finished.

| What was wrong | How we fixed it |
|---|---|
| Three agents could finish a deal without asking any owner | The owner now has a separate key. An agent never sees it |
| Stop only changed a word on the screen. The agent could still sign | Stop is now a signed slip that allows nothing. Every signature an agent makes first checks that slip |
| The first trust formula barely punished a cheat (0.90 became 0.81) | A proven lie now costs all the trust a shop had built, with everyone, and no agent joins a ring with it |
| The planned "bad work" attack was the same as our honest story | We wrote a real one: the cheat says a job is done that it never did |
| A shop could wipe out its own debt with a second bill | Two shops can have only one open bill in each direction |
| The first receipts let a shop that owed ₹1 learn somebody else's ₹45,000 bill | Receipts no longer show the bill's amount |
| A stranger's strange letter could crash the owner's screen | Such letters are refused, and there is a test for them |
| A program killed in the middle of writing a file could not start again | Files are swapped in one step, and a half-written last line is dropped |
| We planned to print the balance of a bill in a separate field on the paper, for our code to read | Then Claude would have had nothing to do. The balance is now in the paper's own words, Claude finds it, and our code checks it |
| The first screens showed numbers that no agent had produced | The screen has no numbers of its own. It shows what the agents say |

## The same code, attacked again

Every test passed. So we asked five new reviewers to attack it, each with a job: a judge, a cheat, someone who breaks programs, someone who
checks every sentence, and someone who has to explain the code. Every line below is now fixed, and has a test.

| What was still wrong | Why the tests had missed it |
|---|---|
| An honest shop could be made to look like a liar, by handing it a receipt with a false signature and letting it pass that on | We had only tested liars |
| One badly made line on the record stopped every agent | We had only tested lines that our own code writes |
| A new bill with the number of a finished one made a real debt vanish | We had only tested new numbers |
| A copied letter was accepted a second time when its signature was written in capital letters | We had never thought of it |
| The record could write a yes late, and wake up a deal that was already dead | We had trusted its clock |
| The Yes button could sign another deal than the one the agent had checked | We had trusted the record to show both the same deal |
| Two clicks at the same moment lost a ring | Our tests press one button at a time |
| A debt vanished without a word when Claude copied one letter wrong, or when the same purchase stood on two days | Our notes had neither |
| On a laptop that sends its web traffic through a proxy, no program could reach another | Our laptop has no proxy |
| An owner who allows only a little made the whole start crash | All our owners allowed the same amount |
| Pressing "plug it back in" twice left a second program running at the same address | Our tests pressed it once |
| An agent told its owner that a dead deal was safe to sign | We had only asked it about open deals |
| On a computer with the text settings of Windows, the deal stopped halfway: its files had no ₹ sign | Our tests ran on a Mac. We found this one ourselves, by making the Mac behave like Windows |

We have no Windows computer. So three more reviewers compared our code with the source code of Python, uvicorn and uv for Windows. They found, for
example, that our own tests would have left ten programs running there, and that the page stays empty if someone opens it inside the zip. We fixed
what they found, but we could not try it on a real Windows computer.

## Claims the AI made that we took out

- "Trust 0.090 became 0.087 under 500 fake reviews." It came from a made-up simulation. Now the real network runs the attack.
- "Our loops cancel 86% of the debt." That is true for our story only because we drew a circle. In Slovenia, where about a thousand firms do this every month, it was 2.4% in 2025.
- "No shop ever sees the whole map." In a town of four shops, two of them can work it out. We now say what each shop does see.
- Two small programs that "proved" our trust rule. They printed the same answer whatever numbers we put in, so they proved nothing. We deleted them.
- "The first project to do this." Others already cancel circles of debt. We say only that we did not find another one that settles the argument first.
