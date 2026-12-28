# Debt Ring

**Three shops' AI agents settle an argument over a bill, then cancel a circle of debt without any cash.**

**Try it:** https://debt-ring.storeos-storefront.workers.dev **Watch it:** https://debt-ring.storeos-storefront.workers.dev/video

Small shops in India sell on credit. Meera owes Kaveri, Kaveri owes Balaji, Balaji owes Meera. None of them has the cash, so nobody pays. Nobody wants to show one office all their debts either, and the shops do not even agree on the numbers.

## The design

- **Every shop has its own agent**: a separate program with its own key and accounts. It asks the shops it owes, "does the money you owe come back to me?", and the question travels on until the circle closes. There is no list of all the debts anywhere.
- **It proves who it is** with a signature on every letter. Its owner signs a slip: what the shop sells, which key speaks for it, up to how many rupees, and until when.
- **All or nothing.** A deal counts only when every owner in the ring has signed it within ten minutes. We killed programs in the middle 141 times, and nothing was ever half cancelled.
- **People stay in charge.** Every step and its reason is in the owner's diary. Only the owner can say yes, no or stop, with a key the agent never sees.
- **One shared record** holds who joined, every deal and every yes. It can refuse, delay or hide a line, but it cannot sign for anyone.

**Our own feature (the bonus): the agents settle an argument.** Kaveri's book says ₹50,000, Meera's says ₹42,000. Meera's agent finds a return note that Kaveri's owner signed. Claude reads whether it explains the gap. Our code checks the signature and the sum. The idea came from India's tax portal: a buyer can reject a seller's bill there, but nobody helps the two find out why they differ.

## Trust, and why it is hard to cheat

Debt turns into trust, rupee for rupee. When two shops cancel ₹42,000 together, a road worth ₹42,000 grows between them. My trust in a shop is the widest way to it, and a way is only as wide as its narrowest road. Fake friends can only build wide roads to each other. A stranger gets ₹2,000, and more with every deal it finishes. (The ₹44,000 at the start comes from old deals we made up.)

| Attack | What was tried | What the network did | Trust in the cheat |
|---|---|---|---|
| Impersonation | Six ways to pass as Kaveri: another key, two look-alike names, a forged, a changed and a copied letter | Refused all six, each with its reason | It never got in |
| Fake reviews | 500 made-up shops, 125 made-up deals of ₹90,000 | By number of deals the cheat is now first of 504 shops. To Meera it is still a stranger | ₹2,000 → ₹2,000 |
| Bad work | Took the job, never did it, and said "done" with made-up signatures | Checked before believing. The cheat's own signed letter is the proof, so even a shop it never cheated now refuses it | ₹44,000 → ₹0 |
| **Bribed friend** (ours) | Two real shops sign a deal that never happened | **It gets through.** The cheat can now tie up our bills for ten minutes, but it cannot take money | ₹2,000 → ₹44,000 |

## What we left out, and why

- **Proof that goods really moved.** Two shops that lie together look honest. Only someone outside, such as a tax office, could tell.
- **Cash for what is left.** The rules can already do it (`tests/test_spark.py`), but it needs a bank and real money.
- **Law, tax, and one person behind two names.** We did not solve these. And in this demo all the keys sit on one laptop.

## AI log

- **Used for:** Claude Code wrote most of the code and the tests. While they run, our agents use Claude Haiku 5.5, the cheapest Claude, to read notes and papers.
- **What it got wrong:** three agents could close a deal without asking any owner, Stop only changed a word on the screen, and an honest shop could be made to look like a liar. Fresh AI reviewers found these in code that the first AI had called finished. Haiku read "saath hazaar" (60,000) wrong nine times out of ten.
- **What we changed or rejected:** each mistake is now a test. Our own code reads every number again, and the owner decides. We rejected the AI's first idea (a school task), the agent frameworks it suggested and its favourite design. The full list is in `AI_LOG.md`.

**Built on:** debt clearing in Slovenia, all-or-nothing deadlines (Bitcoin Lightning), A2A messages, widest-road trust (Cheng and Friedman 2005), lies that prove themselves (PeerReview 2007).
