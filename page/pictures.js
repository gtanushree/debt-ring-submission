// The ring of every moment, and how it moves. How a ring is drawn from rupees is in ring.js.

// ---------------------------------------------------------------- the ring of a moment

// A ring that would have to cross the words does not travel. It opens where it belongs.
function glide(from, to, ms) {
  const start = Math.abs(from.x - to.x) < 10 ? from : { ...to, unit: to.unit * 0.86 }, t = smooth(progress(ms, 0, GLIDE));
  return Object.fromEntries(Object.keys(to).map(key => [key, between(start[key], to[key], t)]));
}
const allSides = (sides, more) => sides.map(side => ({ ...side, ...more }));

function ringsNow() {
  const moment = MOMENTS[state.stage], view = viewNow(), ms = state.ms, isHidden = Boolean(state.refused || state.asksFresh);
  const sides = isAttack() ? [] : readRing(view, now(), diaryNow(view), ringFor(view));
  // a closed ring reaches down to the notebook
  const hidesNotes = ['open', 'number'].includes(state.stage) && !sides.some(side => side.look === 'missing');
  const target = isVisiting() || isHidden && ['network', 'network-after', 'choice'].includes(state.stage) ? BIG : hidesNotes ? HIGH : moment.place,
    place = glide(state.cameFrom || moment.place, target, ms);
  if (isAttack()) return [moment.ring(attackReport(), place, ms)];
  if (isVisiting() || isHidden && ['network', 'network-after', 'choice'].includes(state.stage)) return [drawRing(sides, place)];
  return [moment.ring(sides, place, ms)].flat();
}

// An owner who said yes has signed under the shop's name. The others show what we are waiting for.
function signNames(ring) {
  const said = saidYes(), { names } = placesFor(ring.length);
  return {
    under: Object.fromEntries(ring.map(shop => [shop, said.includes(shop) ? '' : ownerOf(shop) === state.saidNo ? 'said no' : 'not signed'])),
    shapes: ring.filter(shop => said.includes(shop)).map(shop => { const { x, y } = names[ring.indexOf(shop)]; return placeHand(ownerHand(shop), x, y + 36, 104, 46, INK); }),
  };
}
function drawVotes(sides, place) {
  const { shops, rupees } = dealNow(), signed = signNames(shops);
  return drawRing(
    allSides(sides, { dealt: rupees }),
    place,
    { ...signed, words: inHole([[`${saidYes().length} of ${shops.length}`, 82, 8], ['have signed', 34, 48, { weight: 500 }]]) },
  );
}

// open: the ring explains itself
function drawOpen(sides, place) {
  const label = (text, y, more) => [text, 30, y, { weight: 700, fill: PAPER, ...more }];
  return drawRing(sides, place, {
    extra: Object.fromEntries(sides.map(({ owes }) => [owes, `owner ${ownerOf(owes)}`])),
    shapes: [shape('M-84 -62h168v42h-168Z', { fill: PINK }), shape('M-84 -14h168v42h-168Z', { fill: INK })],
    words: inHole([
      label('Pink is debt', -31),
      label('Black is trust', 17),
      label('Thicker is', 60, { weight: 500, fill: INK }),
      label('more rupees', 87, { weight: 500, fill: INK }),
    ]),
  });
}
// number: the amount she decided grows on the ring
function drawNumber(sides, place, ms) {
  const { answered } = momentNamed('number') || {}, t = smooth(progress(ms, 200, 1500));
  const shop = answered && (newest().desks[answered.folder].read.find(({ quote }) => quote === answered.quote) || {}).shop,
    me = answered && nameOf(answered.folder);
  return drawRing(
    sides.map(side => [side.owes, side.owed].includes(shop) && [side.owes, side.owed].includes(me)
      ? { ...side, pink: side.pink * t, countPink: counting(0, side.pink, t), isMoving: t < 1 }
      : side),
    place,
  );
}
// letters: while they travel, a desk knows only what has reached its diary by now
function drawSearch(_, place, ms) {
  const view = viewNow(), ring = ringFor(view), play = replayNow(), letter = state.letter || play.letter;
  const diary = view === 'all' ? [] : facts.run.diary[view].filter(entry => entry.time <= play.clock);
  const marks = letter ? drawLetter(letter, state.letter ? 0.5 : play.way, ring) : { words: [] };
  const outside = Object.values(facts.run.shops).filter(shop => !ring.includes(shop)),
    writer = letter && outside.find(shop => [letter.from, letter.to].includes(shop));
  const middle = writer || (outside.length === 1 ? outside[0] : null);
  return drawRing(
    readRing(view, now(), diary, ring),
    place,
    { ...marks, words: [...(middle ? [word(short(middle), 0, 13, 40, { stretch: '100%', ...nameLook(middle) })] : []), ...marks.words] },
  );
}
const replayNow = () => state.stage === 'letters' && !state.showsAll
  ? replayAt(state.ms)
  : { letter: null, way: 1, clock: allLetters().length ? lastRead(allLetters()) : Infinity };

// choice: how much debt each ring could cancel
function drawOffers(sides, _, ms) {
  const shown = shownOffers();
  if (!shown.length) return drawRing(sides, BIG);
  return shown.map(({ shops, offered }, i) => {
    const whole = money(offered * shops.length), place = shown.length === 1 ? PAIR[1] : PAIR[i];
    return drawRing(readRing(home(), now(), facts.run.diary[home()], shops), glide(shown.length === 1 ? BIG : PAIR[1 - i], place, ms - i * 200), {
      under: Object.fromEntries(shops.map(shop => [shop, ''])),
      words: inHole([[whole, Math.min(59, 530 / whole.length), 18]]),
    });
  });
}
// argument: the part of the bill that comes off
function drawArgument(sides, place, ms) {
  const { seller, buyer, high, low } = findArgument(),
    falls = smooth(progress(ms, argumentTurns().at(-1).from, 900)), // when the seller signs
    i = sides.findIndex(side => side.owes === buyer && side.owed === seller);
  if (i < 0) return drawRing(sides, place);
  const { from, to } = placesFor(sides.length).sides[i], inner = HOLE + thick(sides[i].ink + sides[i].pink) + 9, hinge = point(inner, from);
  const gap = shape(
    flatBand(inner, inner + thick(high - low), from, to - 5),
    { stroke: PINK, width: 5, dash: '15 10', move: `rotate(${(-3.4 * falls).toFixed(2)} ${at(hinge)})` },
  );
  const says = falls ? 'comes off' : `more, says ${short(seller)}`;
  const beside = [
    word(money(high - low), 112, -422, 62, { anchor: 'start', kind: 'out' }),
    word(says, 112, -393, 25, { anchor: 'start', stretch: '100%', weight: 700, kind: 'out' }),
  ];
  return drawRing(sides, place, { shapes: [gap], words: i === 0 ? beside : inHole([[money(high - low), 62, 4], [says, 30, 40, { weight: 500 }]]) });
}
// done: on every side the amount of the deal turns from pink to black, at the same moment
function drawDone(sides, place, ms) {
  const { rupees } = dealNow(),
    t = smooth(progress(ms, TURN.waits, TURN.takes)),
    hasLanded = t === 1,
    isSigned = ms > TURN.waits + TURN.takes + 300 && rupees;
  return drawRing(sides.map(side => turnSide(side, rupees, t, { dealt: hasLanded ? 0 : (1 - t) * rupees, isNew: hasLanded, isMoving: !hasLanded, isSigned })), place,
    { words: inHole([[money(0), 104, 16, { weight: hasLanded ? 800 : 200 }], ['changed hands', 32, 54, { weight: 500 }]]) });
}
// A side while `rupees` of it turn from debt into trust. t is 0 before and 1 after.
function turnSide(side, rupees, t, more) {
  const ink = side.ink - rupees, pink = side.pink + rupees;
  return {
    ...side,
    ink: between(ink, side.ink, t),
    pink: between(pink, side.pink, t),
    countInk: counting(ink, side.ink, t),
    countPink: counting(pink, side.pink, t),
    ...more,
  };
}
// The notes on the left already say what is left of each bill, so the ring does not say it again.
const drawPaper = (sides, place) => drawRing(allSides(sides, { isNew: true, isQuiet: true, isSigned: dealNow().rupees }), place);
function drawGrowth(_, place, ms) {
  const step = growthStep(), t = smooth(progress(ms, 700, 1500)), sides = readRing('all', step, [], step.shops);
  return drawRing(
    sides.map(side => turnSide(side, step.rupees, t, {})),
    place,
    {words: inHole([
      [money(step.trust_after), 84, 8, { weight: weightOf(step.trust_after, 200) }],
      [`trust in ${short(leastTrusted(step))}`, 32, 46, { weight: 500 }],
    ])},
  );
}
// The newcomer in a deal: the shop that the first one trusts least.
function leastTrusted({ shops, desks }) {
  const { trust } = desks[home()];
  return shops.slice(1).reduce((least, shop) => trust[shop] < trust[least] ? shop : least);
}
function drawStopped(sides, place) {
  const deal = dealOf(now()), wasOpen = isTorn(), signed = wasOpen ? signNames(deal.shops) : {}, r = 104, c = r * 0.414;
  const octagon = shape(`M${-c} ${-r}H${c}L${r} ${-c}V${c}L${c} ${r}H${-c}L${-r} ${c}V${-c}Z`, { fill: INK });
  return drawRing(
    allSides(sides, { isQuiet: true }),
    place,
    {
      ...(saidYes().length ? signed : {}),
      shapes: [...(saidYes().length ? signed.shapes || [] : []), octagon],
      words: inHole([['Stopped', 50, 17, { fill: PAPER, stretch: '100%' }]]),
    },
  );
}

// ---------------- the attacks happen in a practice town, with the debts and the trust the report gives

const townSides = ({ debts, roads }, ring) => ring.map(owes => {
  const owed = nextIn(ring, owes);
  return { owes, owed, ink: roadIn(roads, owes, owed), pink: debtIn({ accounts: debts }, owes, owed), look: 'solid' };
});
// The first shop, the one that is attacked or attacks, and the one behind it.
const peopleIn = ({ trust }) => ({ me: trust[0].who, target: trust[0].in_, other: trust[1].who });
const thirdFriend = report => report.debts.map(({ owes }) => owes).find(shop => !Object.values(peopleIn(report)).includes(shop));

function drawFaker(report, place, ms) {
  const { me, target, other } = peopleIn(report);
  return { ...drawRing(townSides(report, [me, target, other]), place, drawRefused(report.tried.length, progress(ms, GLIDE, 2500))), kind: 'far' };
}
const crowdOf = report => ({ shops: report.joined, deals: Number(report.tried[0][0].match(/(\d+) deals/)[1]), rupees: rupeesIn(report.tried[0][0]) });
function drawFakeShops(report, place) {
  const { target } = peopleIn(report), crowd = crowdOf(report), friends = report.trust.filter(({ in_ }) => in_ === target);
  const middle = { x: 34, y: 0 }, spots = [{ x: -318, y: -262 }, { x: -318, y: 262 }], move = `translate(${at(middle)})`;
  const roads = spots.map(({ x, y }) => ({ x: x + 62 - middle.x, y: y * 0.94 })), drawn = drawCrowd(crowd, roads);
  const road = (after, { x, y }) => shape(
    `M${at({ x, y })}L${at({ x: x * 0.17, y: y * 0.17 })}`,
    { stroke: INK, width: (drawn.unitsPerRupee * after).toFixed(2), move },
  );
  const names = friends.flatMap(({ who, after }, i) => [
    word(short(who), spots[i].x, spots[i].y, nameSize(short(who)), { stretch: '100%' }),
    word(money(after), spots[i].x, spots[i].y + 46, 48, { weight: weightOf(after, 200) }),
  ]);
  return {
    ...standAt(place),
    label: `${crowd.shops} fake shops crowd round ${short(target)} in ${crowd.deals} thick little rings. Only hairlines lead from ${short(target)} to ${inList(friends.map(({ who }) => short(who)))}.`,
    shapes: [shape(drawn.ink, { fill: INK, move }), shape(drawn.dots, { fill: INK, move }), ...friends.map(({ after }, i) => road(after, roads[i]))],
    words: [word(short(target), middle.x, 12, 36, { stretch: '100%' }), ...names],
  };
}
function drawLiar(report, place, ms) {
  const { me, target, other } = peopleIn(report), t = progress(ms, 900, 1900), cheated = report.trust.filter(({ before, after }) => after < before);
  const lossOf = side => cheated.find(({ who, in_ }) => [side.owes, side.owed].includes(who) && [side.owes, side.owed].includes(in_));
  const sides = townSides(report, [me, target, other]),
    lost = sides.map(side => lossOf(side) && t > 0 ? { ...side, lost: lossOf(side).before, ink: lossOf(side).after } : side);
  if (t === 0 || !cheated.length) return drawRing(sides, place);
  return drawRing(
    lost,
    place,
    {
      under: { [target]: 'trusted' },
      extra: { [target]: `with ${money(cheated[0].after)}` },
      shapes: dropInk(cheated[0].before, sides.flatMap((side, i) => lossOf(side) ? [i] : []), t),
    },
  );
}
// Real trust on the right, a deal that never happened at the bottom, and what the others now believe on the left.
function drawBribe(report, place, ms) {
  const { me, target } = peopleIn(report), friend = thirdFriend(report), { before, after } = report.trust[0], t = smooth(progress(ms, 900, 1500));
  const ring = [me, friend, target],
    [right] = townSides(report, [me, friend]),
    left = { owes: target, owed: me, ink: between(before, after, t), countInk: counting(before, after, t), pink: 0, look: 'solid', isMoving: true };
  const { from, to } = THREE.sides[1], drawn = [drawSide(right, THREE.sides[0], 0, 3), drawSide(left, THREE.sides[2], 2, 3)];
  return {
    ...standAt(place),
    label: `${short(friend)} has really earned ${money(right.ink)} with ${short(me)}. ${short(friend)} and ${short(target)} signed a deal that never happened. Now ${short(me)} trusts ${short(target)} with ${money(after)}.`,
    shapes: [
      ...drawn.flatMap(side => side.shapes),
      shape(flatBand(HOLE + 1.5, HOLE + thick(right.ink) - 1.5, from, to), { fill: 'url(#stripes)', stroke: INK, width: 3 }),
      shape(`M-92 ${HOLE + 20}h184v70h-184Z`, { fill: GROUND }),
    ],
    words: [
      ...drawn.flatMap(side => side.words),
      ...inHole([['signed, but', 30, HOLE + 50], ['never happened', 30, HOLE + 80]]),
      ...ring.flatMap((shop, i) => drawName(shop, THREE.names[i], {})),
    ],
  };
}
