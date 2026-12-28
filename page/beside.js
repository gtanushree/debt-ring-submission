// Everything that stands beside the ring: notes, letters, slips, bars and the timetable. Each function here gives index.html its words and sizes.

// ---------------------------------------------------------------- what stands beside the ring

const lineHigh = (rupees, unit) => (thick(rupees) * unit).toFixed(2) + 'rem';

// network: the members of this town, with the roads of one moment. A profile is the slip that its owner signed.
// The places were chosen by eye, for one to five shops: the middle of each slip in rem, and its share of the extra room on a wide screen.
// The first three stand where they also stand in the ring of the next moment.
const PLACES = {
  1: [[92, 23, 0.7]],
  2: [[94, 23, 0.6], [62, 60, 0.35]],
  3: [[92, 23, 0.7], [114.5, 65, 1], [56, 60, 0.35]],
  4: [[92, 23, 0.7], [114.5, 65, 1], [66, 60, 0.4], [21, 58.6, 0]],
  5: [[115, 23, 1], [115, 58.5, 1], [68, 58.5, 0.5], [21, 58.5, 0], [69, 23, 0.5]],
};
// How much wider than 136 rem the poster is in this window. The style sheet works out the same as --more.
const extraWidth = () => Math.min(160, innerWidth / parseFloat(getComputedStyle(document.documentElement).fontSize)) - 136;
const poster = Vue.reactive({ extra: extraWidth() });
addEventListener('resize', () => poster.extra = extraWidth());
const TURNS = ['-0.8deg', '0.9deg', '0.6deg', '-1.1deg', '0.7deg']; // paper never lies quite straight
// The questions that an agent can answer, in plain words. One that is not here is shown as it is.
const PLAIN = { 'does this come back?': 'find a circle of debts', 'sign our bill': 'agree on a bill', 'agree your bill': 'bring the whole circle to agree' };

function networkDetails(moment) {
  const shown = folders().slice(0, 5), places = PLACES[shown.length].map(([x, y, share]) => [x + share * poster.extra, y]);
  const placeOf = shop => places[shown.indexOf(folderOf(shop))], roadsAt = ({ desks }) => desks[home()].roads.filter(({ shops }) => shops.every(placeOf));
  const roads = roadsAt(moment), stranger = newMember(shown.map(nameOf), roads);
  // Before and after a deal a rupee is equally thick, so that everybody sees what has grown.
  const widest = roads => thick(Math.max(1, ...roads.map(({ rupees }) => rupees)));
  const unit = Math.min(HIGH.unit, 8 / widest(roadsAt(facts.run.moments[0])), 15 / widest(roads));
  // One slip and one road are explained in a few words. With five slips only the last one has room for that.
  const explained = shown.length === 5 ? 4 : 0, betweenFirst = roads.find(({ shops }) => shown.slice(0, 2).every(folder => shops.includes(nameOf(folder)))) || roads[0];
  const remarks = shown.map((folder, i) => {
    const isStranger = nameOf(folder) === stranger.shop;
    if (i === explained) return isStranger ? `Its profile. ${stranger.says}` : 'Its profile. The owner signed what it may do.';
    return isStranger ? stranger.says : '';
  });
  return {
    members: shown.map((folder, i) => ({
      ...describeMember(moment.desks[folder]),
      look: { left: places[i][0] + 'rem', top: places[i][1] + 'rem', '--turn': TURNS[i], order: 2 * i },
      remark: remarks[i], isOver: i !== explained || explained > 0,
    })),
    roads: roads.map(road => ({
      ...drawRoad(road, road.shops.map(placeOf), unit),
      ...betweenSlips(road.shops.map(shop => shown.indexOf(folderOf(shop)))),
      remark: road === betweenFirst ? `${money(road.rupees)} of deals they finished together.` : '',
    })),
  };
}
// The words on one slip.
function describeMember(desk) {
  const { shop, profile, can } = desk, { owner } = profile, abilities = can.map(text => PLAIN[text] || `“${text}”`);
  return {
    name: agentOf(shop), press: () => introduce(desk), isSpeaking: shop === state.speaker,
    shop: `${shop}, ${profile.sells}. Owner ${owner}`,
    can: abilities.length > 2 ? `${abilities.slice(0, -1).join(', ')}, and ${abilities.at(-1)}.` : `${inList(abilities)}.`,
    may: `cancel up to ${money(profile.may_cancel_up_to)}, and only if ${owner} says yes.`,
    hand: ownerHand(shop), signed: `Signed by ${owner},`, day: signedOn(shop),
  };
}
// A road starts at the left one of its two slips. It is as long as the way to the other one, and turned towards it.
function drawRoad({ shops, rupees }, ends, unit) {
  const [[x, y], [toX, toY]] = ends.sort(([a], [b]) => a - b), right = toX - x, down = toY - y, isThin = thick(rupees) * unit < 3;
  return {
    amount: money(rupees), weight: isThin ? 200 : 800, isThin, isSteep: Math.abs(down) > right, isRising: down < 0,
    label: `${inList(shops.map(short))} have finished deals worth ${money(rupees)} together.`,
    look: { '--x': x + 'rem', '--y': y + 'rem', '--long': Math.hypot(right, down) + 'rem', '--turn': Math.atan2(down, right) + 'rad', '--middle-x': x + right / 2 + 'rem', '--middle-y': y + down / 2 + 'rem', '--thick': lineHigh(rupees, unit) },
  };
}
// On a phone the slips stand under each other. Then a road is only drawn between two that follow one another.
const betweenSlips = ([a, b]) => ({ isApart: Math.abs(a - b) > 1, order: 2 * Math.min(a, b) + 1 });
// The shop with the thinnest roads, if they are much thinner than those of the others.
function newMember(shops, roads) {
  const widestOf = shop => Math.max(0, ...roads.filter(road => road.shops.includes(shop)).map(({ rupees }) => rupees));
  const shop = shops.reduce((least, one) => widestOf(one) < widestOf(least) ? one : least), rupees = widestOf(shop);
  if (!roads.length || rupees * 4 > Math.max(...shops.map(widestOf))) return {};
  return { shop, says: rupees ? `New here. Only ${money(rupees)} so far.` : 'New here. No finished deal so far.' };
}
// The day its owner signed the newest slip. It is on the public record. If nobody can reach the record, there is no date.
function signedOn(shop) {
  const slip = facts.run.record.findLast(line => line.kind === 'slip' && line.who === shop);
  return slip ? new Date(slip.time * 1000).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : '';
}

// open: two answers, each a pink arrow exactly as thick as its rupees
function openDetails() {
  const one = question();
  if (!one) return null;
  const amounts = [...new Set([one.claude_read, one.rupees])].filter(rupees => rupees > 0), pressed = !facts.live && answers()[state.answered];
  const unit = Math.min(BIG.unit, 17 / thick(amounts.reduce((sum, rupees) => sum + rupees, 0)));
  return {
    held: numberWords(one.quote),
    choices: amounts.map(rupees => ({
      amount: money(rupees), weight: weightOf(rupees), ...answerArrow(rupees, unit),
      who: whoReadIt(rupees === one.claude_read),
      label: `${ownerOf(nameOf(one.folder))} says ${money(rupees)}. That ${whoReadIt(rupees === one.claude_read).replace('\n', ' ')}.`,
      // The recording only knows what happened after the number that was really pressed.
      press: () => pressed && pressed.rupees !== rupees ? state.pressedOther = true : pressNumber(one, rupees),
    })),
    says: state.pressedOther
      ? `In this recording ${short(nameOf(one.folder))} pressed ${money(pressed.rupees)}. Press that to go on.`
      : `Nobody guesses. Press what ${short(nameOf(one.folder))} meant.`,
  };
}
const whoReadIt = isClaude => isClaude ? 'is what\nClaude read' : 'is what our own\nword list says';
function answerArrow(rupees, unit) {
  const high = thick(rupees), head = Math.min(56, Math.max(14, high * 0.4)), rem = high * unit, hasRoom = rem > 9;
  return {
    box: `0 0 540 ${high}`,
    d: `M0 0H${540 - head}L540 ${high / 2}L${540 - head} ${high}H0Z`,
    high: rem.toFixed(2) + 'rem',
    color: hasRoom ? PAPER : INK,
    over: hasRoom ? '0rem' : '9.8rem',
    left: hasRoom ? '1.8rem' : '0',
    up: ((hasRoom ? (rem - 7.75) / 2 : rem + 1.58)).toFixed(2) + 'rem',
  };
}
// open and number: the notebook, and what this desk cannot see
function notesDetails() {
  const view = viewNow(), missing = readRing(view, now(), diaryNow(view), ringFor(view)).find(side => side.look === 'missing');
  // While she is asked, the ring of ink is round that question. Afterwards it is round the one she answered.
  const isAsked = state.stage === 'open', { answered } = momentNamed('number') || {};
  const asked = isAsked ? question() : answered && answered.folder === view ? answered : null;
  // The shopkeeper herself says her line, if her voice was saved. This is a person, and not her agent.
  const owner = ownerOf(nameOf(view)), sentence = ({ parts }) => parts.map(({ text }) => text).join('');
  const lines = readNotes(now().desks[view], asked && !isAsked ? asked.rupees : 0, asked?.quote).map(note => ({ ...note, isHeard: secondsOf(owner, sentence(note)) > 0 }));
  return {
    label: `${short(nameOf(view))}’s own notes`, lines, owner, toHear: lines.find(note => note.isHeard), say: note => speak(owner, sentence(note)),
    unseen: missing && !now().desks[view].trouble ? `What ${short(missing.owes)} owes ${short(missing.owed)}, ${agentOf(nameOf(view))} cannot see.` : '',
  };
}

// letters: the one that is being read, as a sheet of paper. A desk that has no part in it sees only that it exists.
function letterDetails() {
  const letter = state.letter || replayNow().open, view = viewNow();
  if (!letter) return null;
  const { from, to } = letter,
    verb = letter.isQuestion ? 'asks' : 'answers',
    isHeard = !canRead(view, letter) && !state.letter && turnsNow().some(turn => turn.voice && turn.letter === letter), // you hear it, this agent does not
    isOpen = canRead(view, letter) || isHeard,
    says = isOpen ? sayLetter(letter) : `${short(from)} ${verb} ${short(to)}.`;
  const seconds = time => (time - firstSent(allLetters())).toFixed(3) + ' s';
  return {
    n: letter.n,
    isOpen,
    says,
    who: isOpen ? `${agentOf(from)} ${verb} ${agentOf(to)}` : 'A sealed letter',
    size: says.length > 62 ? '5.4rem' : says.length > 34 ? '6.4rem' : '7.6rem',
    hand: agentHand(from),
    digits: letter.signature.slice(0, 16).match(/.{4}/g).join(' '),
    key: `Checked with ${short(from)}’s key. It is real.`,
    when: `sent at ${seconds(letter.time)}, ${letter.isLost ? 'and nobody read it' : `read at ${seconds(letter.arrives)}`}`,
    isHeard,
    why: view === 'all' ? '' : `${isHeard ? 'Only you hear this. ' : ''}${agentOf(nameOf(view))} is not part of this letter, so it cannot read it. It can only wait.`,
  };
}

// choice: the ring we chose, and the best one we turned down
function shownOffers() {
  const deal = dealNow(), chosen = deal && offers().find(({ shops }) => shops.join() === deal.shops.join());
  return [...(chosen ? [chosen] : []), ...offers().filter(offer => offer !== chosen)].slice(0, 2);
}
function choiceDetails() {
  const shown = shownOffers(), deal = dealFound(), { met } = lastSearch().desks[home()];
  const isNew = (shop, i) => i === 0 || !shown[0].shops.includes(shop),
    people = shown.map(({ shops }, i) => shops.slice(1).filter(shop => isNew(shop, i)));
  const unit = Math.min(PAIR[0].unit, 6.5 / thick(Math.max(1, ...people.flat().map(shop => met[shop].trust))));
  return {
    hasDeal: Boolean(deal), offers: shown.map((offer, i) => ({
      amount: money(offer.offered),
      bills: `off each\nof ${offer.shops.length} bills`,
      isCrowded: people[i].length > 2 || people[i].some(shop => short(shop).length > 9),
      left: shown.length === 1 || i ? 'calc(68rem + var(--more) * 0.5)' : '4rem',
      // a ring of two is wider at the top, so its amount stands further to the left
      amountLeft: offer.shops.length === 2 ? (shown.length === 1 || i ? 'calc(61rem + var(--more) * 0.5)' : '1rem') : null,
      because: whyThis(offer, deal, i), isChosen: Boolean(deal) && i === 0,
      shops: !deal
        ? []
        : people[i].map(shop => ({
          ...trustBar(met[shop].trust, unit),
          name: short(shop),
          claim: `${met[shop].owner}, sells ${met[shop].sells}. Allows deals up to ${money(met[shop].may_cancel_up_to)}, signed.`,
        })),
    })),
    can: `Every agent answers: ${now().desks[home()].can.map(text => `“${text}”`).join(', ')}.`,
    more: moreAbout(shown, deal),
  };
}
// Under the bars: why less comes off than the chosen ring offered, or how many rings we do not show.
function moreAbout([chosen], deal) {
  if (deal && offers().length > 1 && chosen.rupees < chosen.offered) return `${whoIsTheLimit(chosen)}. So only ${money(chosen.rupees)} comes off.`;
  return offers().length > 2 ? `${inWords(offers().length - 2)} more came back. They are worth less to her.` : '';
}
// Why this ring was chosen, or why not: it failed on the way, or it is worth less to us.
function whyThis(offer, deal, i) {
  const failed = gaveUpOn(offer.shops), me = agentOf(nameOf(home()));
  if (failed) return `${me} gave up on this ring. ${upper(failed)}`;
  if (deal && i === 0) return offers().length > 1 && offer.rupees === offer.offered ? shorten(offer.why).replace(/^we trust/, `${me} trusts`) + '.' : '';
  if (!deal) return '';
  if (offer.rupees === offer.offered) return `This one takes less debt away, so ${me} turns it down.`;
  return `${whyLess(offer)}, and it turns ${offer.offered > shownOffers()[0].offered ? 'the bigger ring' : 'this ring'} down.`;
}
// Why less can come off than the ring offered: we do not trust everybody in it that far.
const whyLess = offer => `${whoIsTheLimit(offer)}. So only ${money(offer.rupees)} of each bill can come off`;
const whoIsTheLimit = ({ why }) => upper(shorten(why)).replace(/^We trust (.+) with only (₹[\d,]+)/, `${agentOf(nameOf(home()))} trusts $1 with $2`);
// Trust as a black bar, exactly as thick as the ring next to it. A thin bar has its number above it.
function trustBar(rupees, unit) {
  const high = thick(rupees) * unit, isThin = high < 3;
  return { amount: money(rupees), weight: weightOf(rupees, 200), high: high.toFixed(2) + 'rem', color: isThin ? INK : PAPER, isThin };
}

// argument: the lines appear one after the other and stay. The papers come with the letter that shows one, the verdict comes at the end.
function argumentDetails() {
  const { seller, buyer, papers, checked } = findArgument(), turns = argumentTurns(), last = papers.findIndex(paper => paper.settles),
    shown = papers.slice(Math.max(0, last - 1), Math.max(0, last - 1) + 2);
  const owner = ownerOf(seller).length > 14 ? 'Its owner' : ownerOf(seller);
  const reason = checked && shorten(checked.slice('Checked it: '.length).split('. ')[0].replace(/^our owner's/, `${owner}’s`));
  return {
    lines: turns.map(({ letter, from }) => ({ who: agentOf(letter.from), says: `“${sayLetter(letter)}”`, isSaid: state.ms >= from })),
    hasPapers: state.ms >= (turns.find(({ letter }) => letter.body.paper) || turns.at(-1)).from, isDecided: state.ms >= turns.at(-1).until,
    slips: shown.map(paper => ({
      ...paper,
      small: paper.body.length > 110,
      owner: ownerOf(paper.signedBy),
      hand: ownerHand(paper.signedBy),
      verdict: paper.settles ? 'This settles it.' : 'This does not settle it.',
    })),
    checked: leftRing(seller, buyer) || (reason ? `${short(seller)}’s own agent checked it before giving in. ${reason}.` : ''),
  };
}

// The argument was about a ring that our agent gave up. Then the owners are asked about another one.
function leftRing(seller, buyer) {
  const { shops } = dealNow();
  return shops.includes(seller) && shops.includes(buyer) ? '' : `${agentOf(nameOf(home()))} gave up on the ring with ${short(seller)}. The owners are asked about the one with ${short(shops[1])}.`;
}

// owners: what the deal does to the one who is asked, in the program's own words
function ownerDetails() {
  const shop = nextOwner(), { shops } = dealNow(), says = now().desks[folderOf(shop)].deals.at(-1).for_you.map(shorten);
  const later = shops.filter(one => one !== shop && !saidYes().includes(one)).map(ownerOf), minutes = signMinutes();
  const rest = later.join(', then ');
  return {
    name: ownerOf(shop), shop, isLong: says.join(' ').length + rest.length > 180 || shop.length > 22, lines: says.slice(0, -1), last: says.at(-1),
    later: later.length
      ? `Then ${rest}. ${upper(every(shops.length))} within ${minutes}, or nothing happens.`
      : `The last of the ${lower(inWords(shops.length))}. After ${minutes} it is too late.`,
  };
}
// How long the owners have. agent.py writes it in the diary: "... say yes within 10 minutes."
function signMinutes() {
  const line = facts.run.diary[home()].findLast(({ text }) => /within \d+ minute/.test(text));
  const minutes = line ? Number(line.text.match(/within (\d+)/)[1]) : 0;
  if (!minutes) return 'the time that was agreed';
  return minutes === 1 ? '1 minute' : `${minutes} minutes`;
}

// done: the number that starts as the heaviest on the page and ends as a thin one
function doneDetails() {
  const { rupees, shops } = dealNow(),
    t = smooth(progress(state.ms, TURN.waits, TURN.takes)),
    hasLanded = t === 1,
    gone = money(rupees * shops.length);
  const roads = shops.map(shop => trustBetween(now(), shop, nextIn(shops, shop))), isSame = roads.every(road => road === roads[0]);
  return {
    gone, hasLanded, weight: Math.round(between(800, 200, t)), size: (between(18, 23, t) * Math.min(1, 9 / gone.length)).toFixed(2) + 'rem',
    says: [
      `${money(rupees)} on every side ${hasLanded ? 'turned' : 'is turning'} from debt into trust.`,
      ...(hasLanded
        ? [
          `They now trust each other with ${isSame ? '' : 'at least '}${money(Math.min(...roads))}.`,
          `The agents settled it in ${secondsFor(allLetters()).toFixed(2)} seconds. ${inWords(shops.length)} people decided.`,
        ]
        : []),
    ],
  };
}

// paper: one note for each owner, with what came off which bill
function paperDetails() {
  const { rupees, shops } = dealNow(),
    sheet = { off: `${money(rupees)} off each bill`, hands: shops.map(ownerHand), signedBy: `Signed by ${inList(shops.map(ownerOf))}` };
  const billsOf = shop => shops.map(owes => ({ owes, owed: nextIn(shops, owes) })).filter(({ owes, owed }) => [owes, owed].includes(shop)).map(({ owes, owed }) => {
    const left = debtIn(now().desks[folderOf(shop)], owes, owed);
    return { who: `${short(owes)} owes ${short(owed)}`, was: money(left + rupees), left: `${money(left)} left` };
  });
  // Many notes or long numbers have no room side by side. Then one sheet for all holds every bill once.
  const isWide = shop => ownerOf(shop).length > 14 || billsOf(shop).some(({ who, was, left }) => (was + left).length > 21 || who.length > 22);
  const isTooWide = shops.length > 3 || shops.some(isWide);
  if (isTooWide) return {
    ...sheet,
    isOneSheet: true,
    notes: [{ owner: 'all owners', bills: shops.map(shop => billsOf(shop).find(({ who }) => who.startsWith(`${short(shop)} owes`))) }],
  };
  return { ...sheet, notes: shops.map(shop => ({ owner: ownerOf(shop), bills: billsOf(shop) })) };
}

function growthDetails() {
  const steps = facts.run.growth.slice(0, state.grown), { trust_after, shops } = growthStep();
  // The next deal may be as big as the trust, but no owner's own limit may be smaller.
  const next = Math.min(trust_after, ...shops.map(shop => deskOf(shop).profile.may_cancel_up_to)), unit = Math.min(BIG.unit, 4 / thick(next));
  const row = (rupees, note, isNext) => ({ amount: money(rupees), note, weight: weightOf(rupees, 200), high: lineHigh(rupees, unit), isNext });
  return { steps: [...steps.map(({ rupees }) => row(rupees, 'off each side')).slice(-3), row(next, 'is the most the next one may be', true)] };
}

// stopped, or an owner said no: the slip that waited for signatures is torn in two
const isTorn = () => state.stage === 'owners'
  ? Boolean(state.saidNo)
  : dealOf(now()) && dealOf(now()).state !== 'done' && dealOf(now()).state !== 'open' && !['open', 'number'].includes(state.stoppedFrom);
function tornDetails() {
  const { rupees, shops } = dealNow(), said = saidYes();
  return {
    label: `The slip for ${money(rupees)}, torn in two`,
    off: `${money(rupees)} off each of ${shops.length} bills`,
    names: shops.map(shop => ({ name: ownerOf(shop), hand: said.includes(shop) ? ownerHand(shop) : { d: '', view: '0 0 1 1' } })),
  };
}

// Another shop's desk: its own notes, its own diary, its own part of the ring.
function visitDetails() {
  const view = viewNow(), ring = ringFor(view), desk = now().desks[view], sides = readRing(view, now(), diaryNow(view), ring);
  const isInRing = ({ owes, owed }) => ring.includes(owes) && nextIn(ring, owes) === owed;
  return {
    unseen: sides.filter(side => side.look === 'missing').map(({ owes, owed }) => `What ${short(owes)} owes ${short(owed)}, it cannot see.`).join(' '),
    notes: readNotes(desk), title: `The last lines of ${short(nameOf(view))}’s own diary`, diary: diaryNow(view).slice(-3).map(({ text }) => text),
    elsewhere: desk.accounts.filter(bill => !isInRing(bill)).map(({ owes, owed, rupees }) => `${short(owes)} also owes ${short(owed)} ${money(rupees)}. That is not part of this ring.`).join(' '),
  };
}
// All desks at once: what each of them can see of the ring.
function unionDetails() {
  return folders().map(folder => {
    const sides = readRing(folder, now(), diaryNow(folder), ringFor('all'));
    return {
      name: short(nameOf(folder)),
      sees: sides.every(side => side.look === 'missing') ? 'sees none of it' : 'sees this',
      ring: drawRing(allSides(sides, { isBare: true }), BIG, { isNameless: true }),
    };
  });
}

// ---------------- the attacks

const attackBars = unit => ['before', 'after'].map(when => {
  const { in_, [when]: rupees } = attackReport().trust[0];
  return { ...trustBar(rupees, unit), says: `trust in ${short(in_)}, ${when}` };
});
function triesDetails() {
  const { tried } = attackReport();
  const firstSentence = text => tidy(text).split('. ')[0].replace(/\.?$/, '.'), onOneLine = text => text.length > 75 ? shorten(text) : text;
  return {
    gap: Math.min(0.55, 10.1 / tried.length - 1.37).toFixed(2) + 'rem',
    lines: tried.map(([what, answer]) => ({ what: tidy(what), answer: onOneLine(firstSentence(answer)) })),
  };
}
function liarDetails() {
  const report = attackReport(), { target, other } = peopleIn(report), knownShop = folderOf(other) && folderOf(target);
  const tries = report.tried.map(([what, answer]) => ({ what: `${short(target)} ${lower(tidy(what))}`, answer: answer.includes(', but ') ? `It ${tidy(answer).split(', but ')[1]}` : tidy(answer) }));
  return {
    hands: knownShop
      ? [
        { says: `${short(other)}’s name, drawn from the wrong key`, hand: drawHand([...deskOf(target).key].reverse().join('')), isFalse: true },
        { says: `The same name, drawn from ${short(other)}’s own key`, hand: agentHand(other) },
      ]
      : [],
    tries,
    next: `The next ring leaves ${short(target)} out and asks ${short(report.next_ring.shops[1])} instead, for only ${money(report.next_ring.rupees)}.`,
  };
}
function bribeDetails() {
  const report = attackReport(), { me, target } = peopleIn(report), { before, after } = report.trust[0], friend = thirdFriend(report);
  const isAll = after === roadIn(report.roads, me, friend);
  return {
    before: money(before),
    after: money(after),
    thin: weightOf(before, 150),
    fat: weightOf(after),
    whose: `${short(me)}’s trust in ${short(target)}, before and after.`,
    limit: `The lie raised it to ${money(after)}${isAll ? `, exactly what ${short(friend)} had earned, and not a rupee more` : ''}.`,
  };
}

// ---------------- the white band: the timetable of the letters, or the record drawn the same way

function bandDetails() {
  const isRecord = state.stage === 'paper', view = viewNow(), play = replayNow(), seen = folder => view === 'all' || view === folder;
  const isCrowded = folders().length > 4,
    longest = Math.max(...folders().map(folder => short(nameOf(folder)).length)),
    nameSize = Math.min(2.2, 14 / folders().length, 28 / longest).toFixed(2) + 'rem';
  const rows = folders().map(folder => ({
    name: short(nameOf(folder)),
    under: isCrowded || ownerOf(nameOf(folder)).length > 14
      ? ''
      : `${ownerOf(nameOf(folder))}, port ${newest().desks[folder].profile.address.split(':').pop()}`,
    at: rowPart(folder),
    size: nameSize,
    weight: seen(folder) ? 800 : 400,
    seen: seen(folder) ? 1 : 0.64,
  }));
  if (isRecord) return { ...recordBand(), rows, label: 'The signed record, line by line', right: '29rem' };
  const letters = (state.showsAll ? allLetters() : searchLetters()), mine = letters.filter(letter => canRead(view, letter));
  const reading = state.letter || play.letter, start = firstSent(letters);
  const drawn = drawTimes({
    view,
    letters: mine,
    start,
    end: lastRead(letters),
    clock: play.clock,
    current: reading && canRead(view, reading) ? reading : null,
    hasTags: !state.showsAll,
  });
  const cursor = drawn.x(play.clock), isPlaying = Boolean(play.letter) && !state.letter;
  const sealed = state.showsAll ? [] : letters.filter(letter => !canRead(view, letter) && letter.time < play.clock);
  return {
    ...drawn, rows, label: 'When each letter was sent and read', right: state.showsAll ? '24rem' : '4rem', isPlaying,
    now: cursor / 10 + '%',
    clock: (play.clock - start).toFixed(3) + ' s',
    labels: drawn.labels.filter(label => !isPlaying || Math.abs(label.at - cursor) > (label.at ? 55 : 100)),
    gap: sealed.length && view === home() ? sealedWords(sealed.length, nameOf(view)) : '',
    gapTop: folders().length % 2 ? 50 + 50 / folders().length + '%' : '50%',
    gapLeft: sealed.length ? Math.min(40, drawn.x(sealed[0].time) / 10) + '%' : '0',
    owners: state.showsAll ? ownersBeside() : [],
  };
}
function recordBand() {
  const { bent_line: line, bent_from: from, bent_to: to } = facts.run.check, { isBent } = state;
  return {
    ...drawRecord(facts.run.record, isBent && line, to),
    says: line ? isBent ? `Line ${line} said ${money(from)}. Now it says ${money(to)}.` : `Line ${line} says ${money(from)}.` : '',
    button: isBent ? 'Put it back' : 'Change one digit',
    press: () => { state.isBent = !isBent; },
    key: 'Line by line, each one tied to the one before. A large mark is a deal, a small one a signature.',
  };
}
function ownersBeside() {
  const deal = dealNow(), said = deal ? state.returnTo && dealOf(momentBeforeAside())?.said_yes || [] : [];
  return deal
    ? deal.shops.map(shop => ({ at: rowPart(folderOf(shop)), weight: said.includes(shop) ? 800 : 400, says: ownerOf(shop) + (said.includes(shop) ? ' said yes' : ', not yet') }))
    : [];
}
// The facts of the place in the story from which the visitor opened all the letters.
function momentBeforeAside() {
  if (facts.live) return newest();
  if (isSettled(state.returnTo)) return momentNamed('done');
  return momentNamed(state.yes ? `yes-${state.yes}` : 'asked');
}
const sealedWords = (count, shop) => `${inWords(count)} ${count === 1 ? 'letter' : 'letters'} between the others. ${agentOf(shop)} cannot read ${count === 1 ? 'it' : 'them'}.`;
