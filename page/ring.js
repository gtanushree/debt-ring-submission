// From rupees to shapes: the ring, the letters, the timetable and the hands.
// The one rule: thickness is rupees. Pink is debt, black is trust, and both use the same scale.

// The colours themselves are in style.css, in the line that begins with :root.
const PINK = 'var(--pink)', INK = 'var(--ink)', PAPER = 'var(--paper)', GROUND = 'var(--ground)';

const HOLE = 130;      // the hole in the middle of the ring. The big ring is 840 units wide, with 0,0 in its middle
const THICKEST = 260;  // the thickest side of any ring in this town

let unitsPerRupee = 0;  // how thick one rupee is
let heavyAmount = 1;    // from this amount on, numbers are printed in the heaviest type

// Between two shops, a deal turns debt into trust, and the sum stays the same. So this scale fits the whole story.
function setScale(desks, heavy) {
  const sides = desks.flatMap(({ bills, roads }) => bills.map(({ owes, owed, rupees }) => rupees + roadIn(roads, owes, owed)));
  unitsPerRupee = THICKEST / Math.max(1, ...sides);
  heavyAmount = heavy;
}
const thick = rupees => rupees * unitsPerRupee;
const money = rupees => '₹' + Math.round(rupees).toLocaleString('en-IN');
// Type follows the rule too: a small amount is hair-thin, a big one is heavy.
const weightOf = (rupees, lightest = 100) => Math.max(lightest, Math.round(100 + 700 * Math.min(1, rupees / heavyAmount)));

// ---------------------------------------------------------------- moving: everything is worked out from the milliseconds since the moment began

const clamp = (n, low = 0, high = 1) => Math.min(high, Math.max(low, n));
const between = (a, b, t) => a + (b - a) * t;
const progress = (ms, from, takes) => clamp((ms - from) / takes);
const smooth = t => t < 0.5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2;
// A moving number counts in whole thousands, so the eye can follow. At rest it is exact.
const counting = (a, b, t) => t === 0 ? a : t === 1 ? b : Math.round(between(a, b, t) / 1000) * 1000;

// ---------------------------------------------------------------- shapes and words

const shape = (d, more) => ({ d, fill: 'none', stroke: 'none', width: 0, dash: 'none', move: '', ...more });
const word = (text, x, y, size, more) => ({
  text,
  x: x.toFixed(1),
  y: y.toFixed(1),
  size,
  fill: INK,
  stroke: 'none',
  width: 0,
  weight: 800,
  anchor: 'middle',
  stretch: '75%',
  kind: size < 30 ? 'fine' : '',
  ...more,
});
// Words in the hole of the ring: [text, size, height, more]
const inHole = lines => lines.map(([text, size, y, more]) => word(text, 0, y, size, more));

// Angles are in degrees. 0 is to the right, 90 is down, and they grow clockwise.
const point = (radius, angle) => ({ x: radius * Math.cos(angle * Math.PI / 180), y: radius * Math.sin(angle * Math.PI / 180) });
const at = ({ x, y }) => `${x.toFixed(1)} ${y.toFixed(1)}`;
function curve(radius, from, to) {
  const isLong = Math.abs(to - from) > 180 ? 1 : 0, isClockwise = to > from ? 1 : 0;
  return `A${radius.toFixed(1)} ${radius.toFixed(1)} 0 ${isLong} ${isClockwise} ${at(point(radius, to))}`;
}
const arc = (radius, from, to) => `M${at(point(radius, from))} ${curve(radius, from, to)}`;

// Trust goes both ways, so a black band has two flat ends.
function flatBand(inner, outer, from, to) {
  if (outer - inner < 0.3) return '';
  return `${arc(inner, from, to)} L${at(point(outer, to))} ${curve(outer, to, from)}Z`;
}
// Debt has a direction, so a pink band ends in a point aimed at the shop that is owed. The neck is where the point begins.
function neckOf(inner, outer, to) {
  const high = outer - inner, head = Math.min(46, Math.max(Math.min(10, high), high * 0.36));
  return to - head / ((inner + outer) / 2) * 180 / Math.PI;
}
function arrowBand(inner, outer, from, to) {
  if (outer - inner < 0.3) return '';
  const neck = neckOf(inner, outer, to), tip = point((inner + outer) / 2, to);
  return `${arc(inner, from, neck)} L${at(tip)} L${at(point(outer, neck))} ${curve(outer, neck, from)}Z`;
}

// ---------------------------------------------------------------- where the shops and the sides of a ring are

// Nearly every ring has three shops, and these places were chosen by eye. wordsAt are the angles where a level number has most room.
const THREE = {
  angles: [-90, 30, 150],
  names: [{ x: 0, y: -318 }, { x: 240, y: 133 }, { x: -240, y: 133 }],
  sides: [
    { from: -73, to: 14, wordsAt: [-46, -42, -50, -38, -54, -34, -58, -30], signedAt: [-61, 3] },
    { from: 46, to: 134, wordsAt: [90], signedAt: [55, 125] },
    { from: 166, to: 253, wordsAt: [226, 222, 230, 218, 234, 214, 238, 210], signedAt: [177, 241] },
  ],
};
// Any other ring: the shops stand evenly round the circle, the first one at the top.
function placesFor(count) {
  if (count === 3) return THREE;
  const step = 360 / count, gap = 17, angles = Array.from({ length: count }, (_, i) => -90 + i * step);
  const names = angles.map(angle => angle === -90 ? { x: 0, y: -318 } : { x: point(268, angle).x, y: point(268, angle).y - 14 });
  const sides = angles.map(angle => {
    const from = angle + gap, to = angle + step - gap, middle = (from + to) / 2;
    return { from, to, wordsAt: [0, 4, -4, 8, -8, 12, -12].map(turn => middle + turn), signedAt: [from + 11, to - 11] };
  });
  return { angles, names, sides };
}

// Is a level box, with its middle at x,y, wholly inside the band?
function boxFits({ x, y }, wide, high, inner, outer, { from, to }) {
  const farthest = Math.hypot(Math.abs(x) + wide / 2, Math.abs(y) + high / 2);
  const nearest = Math.hypot(Math.max(0, Math.abs(x) - wide / 2), Math.max(0, Math.abs(y) - high / 2));
  if (farthest > outer - 5 || nearest < inner + 5) return false;
  return [[-1, -1], [1, -1], [-1, 1], [1, 1]].every(([right, down]) => {
    const angle = Math.atan2(y + down * high / 2, x + right * wide / 2) * 180 / Math.PI;
    const fromMiddle = Math.abs(((angle - (from + to) / 2) % 360 + 540) % 360 - 180);
    return fromMiddle < (to - from) / 2 - 4;
  });
}
// The largest size at which a text stands level inside a band. Null if there is no room at all.
function fitWords(text, inner, outer, place, largest, smallest) {
  for (let size = largest; size >= smallest; size -= 2) {
    for (const angle of place.wordsAt) {
      const p = point((inner + outer) / 2, angle);
      if (boxFits(p, text.length * size * 0.4, size * 0.72, inner, outer, place)) return { x: p.x, y: p.y + size * 0.36, size };
    }
  }
  return null;
}

// ---------------------------------------------------------------- one side of the ring: black first, pink standing on it

// side: owes, owed, ink and pink in rupees, and look. look is 'solid', 'at least', 'undecided' or 'missing'.
function drawSide(side, place, index, count) {
  if (side.look === 'missing') return { shapes: [], words: [] };
  const { from, to } = place;
  const border = HOLE + thick(side.lost || side.ink), edge = border + thick(side.pink);  // when trust is lost, the pink stays where it was
  const dashed = { stroke: PINK, width: 5, dash: '15 10' }, shapes = [], words = [];

  if (side.lost) shapes.push(shape(flatBand(HOLE + 2, border - 2, from, to), { stroke: INK, width: 3, dash: '11 9' }));
  else shapes.push(shape(flatBand(HOLE, border, from, to), { fill: INK }));
  if (side.look === 'solid') shapes.push(shape(arrowBand(border, edge, from, to), { fill: PINK }));
  if (side.look === 'at least') shapes.push(shape(arrowBand(border + 4, edge - 2, from, to), dashed));
  if (side.look === 'undecided') side.guesses.forEach(guess => shapes.push(shape(arrowBand(border + 4, border + thick(guess), from, to), dashed)));
  // The amount of the deal is marked on the pink with a white dashed line.
  if (side.dealt) shapes.push(shape(arc(border + thick(side.dealt) - 4, from + 0.5, side.pink > side.dealt * 1.2 ? to - 5 : to - 9), { stroke: PAPER, width: 4, dash: '13 9' }));
  if (side.isBare) return { shapes, words };

  const inkNumber = sayInk(side, place, border);
  words.push(...inkNumber.words);
  if (!side.lost) shapes.push(...drawDealLines(side, place, inkNumber.box));
  words.push(...sayPink(side, place, index, count, border, edge));
  if (count < 5 && thick(side.isSigned || 0) > 30) { // a short side or a thin deal has no room for two hands
    [side.owes, side.owed].forEach((shop, end) => {
      const p = point(border - thick(side.isSigned) / 2 + 2, place.signedAt[end]);
      shapes.push(placeHand(ownerHand(shop), p.x, p.y, 72, 36, PAPER));
    });
  }
  return { shapes, words };
}

// The number on the black band, and the box it covers.
function sayInk(side, place, border) {
  const text = money(side.countInk ?? side.ink), fits = fitWords(text, HOLE, border, place, side.isNew ? 80 : 96, 24);
  if (!fits) return { words: [], box: null };
  const look = side.lost ? { fill: INK, weight: 200 } : { fill: PAPER, weight: weightOf(side.ink) };
  return {
    words: [word(text, fits.x, fits.y, fits.size, look)],
    box: { x: fits.x, y: fits.y - fits.size * 0.32, wide: text.length * fits.size * 0.4 + 14, high: fits.size },
  };
}
// Trust is made of finished deals. A fine line stands between one deal and the next, and a wider one before the newest.
function drawDealLines(side, place, box) {
  let sum = 0;
  const deals = facts.run.record.filter(line => line.kind === 'deal' && [side.owes, side.owed].every(shop => line.says.includes(short(shop))));
  const edges = deals.map(line => sum += rupeesIn(line.says)).filter(edge => edge < side.ink - 100);
  return edges.map((rupees, i) => shape(cutArc(HOLE + thick(rupees), place, box), { stroke: GROUND, width: side.isNew && i === edges.length - 1 ? 5 : 1.5 }));
}
const rupeesIn = text => Number((text.match(/₹([\d,]+)/) || ['', '0'])[1].replace(/,/g, ''));
// A curved line that stops where a number stands, like a contour on a map. It is drawn in steps of one degree.
function cutArc(radius, { from, to }, box) {
  let d = '', isDrawing = false;
  for (let angle = from; angle <= to; angle++) {
    const p = point(radius, angle), isCovered = box && Math.abs(p.x - box.x) < box.wide / 2 && Math.abs(p.y - box.y) < box.high / 2;
    if (!isCovered) d += (isDrawing ? 'L' : 'M') + at(p);
    isDrawing = !isCovered;
  }
  return d;
}

// The number on the pink band. If the band is too thin for it, the number stands beside the ring.
function sayPink(side, place, index, count, border, edge) {
  const smallest = count < 5 ? 30 : 24;
  if (side.unknown) return [];
  if (side.look === 'undecided') return sayGuesses(side, place, border);
  const outer = side.dealt ? border + thick(side.dealt) - 8 : edge, room = { ...place, to: neckOf(border, edge, place.to) + 6 };
  const text = money(side.countPink ?? side.pink), look = { fill: side.look === 'solid' ? PAPER : INK, weight: weightOf(side.pink) };
  const isLeast = side.look === 'at least';
  const oneLine = side.pink > 0 && isLeast && fitWords(`${text} or more`, border, outer, room, 60, 34);
  if (oneLine) return [word(`${text} or more`, oneLine.x, oneLine.y, oneLine.size, look)];
  const inDeal = side.pink > 0 && fitWords(text, border, outer, room, 88, smallest),
    fits = inDeal || side.pink > 0 && fitWords(text, border, edge, room, 60, smallest);
  if (side.dealt && !inDeal) Object.assign(look, { stroke: PINK, width: 12 }); // the number stands on the dashed line, so it gets a pink edge
  if (!fits) return side.isMoving || side.isQuiet ? [] : sayBeside(side, place, index, count, edge);
  if (!isLeast) return [word(text, fits.x, fits.y, fits.size, look)];
  return [word(text, fits.x, fits.y - 16, fits.size * 0.88, look), word('or more', fits.x, fits.y + 12, Math.min(30, fits.size))];
}
function sayGuesses({ guesses }, place, border) {
  const p = point(border + thick(Math.max(...guesses)) / 2 + 2, place.wordsAt[0] + 10), more = guesses.slice(1);
  return [word(money(guesses[0]), p.x, p.y, 48), ...more.map(guess => word(`or ${money(guess)}?`, p.x, p.y + 36, 32, { weight: 300 }))];
}
// Beside a ring of many shops there is most room at the lower end of a side.
const lowEnd = ({ from, to }) => point(1, (from + to) / 2).x > 0 ? to - 4 : from + 4;
function sayBeside(side, place, index, count, edge) {
  const beside = (text, x, y, size, anchor, weight) => word(text, x, y, size, { anchor, weight, stretch: size > 40 ? '75%' : '100%', kind: 'out' });
  const amount = side.countPink ?? side.pink, isLeast = side.look === 'at least';
  const lines = (x, y, anchor) => [
    `${short(side.owes)} owes`,
    short(side.owed),
    amount ? money(amount) : 'nothing',
  ].map((text, i) => beside(text, x, y + i * 23, 22, anchor, i === 2 ? 800 : 400));
  if (count === 3 && index === 0) return lines(378, -304, 'end');
  const isBelow = count === 3 && index === 1 && edge < 300; // a thin side at the bottom: its words stand between the two names
  const middle = isBelow ? 90 : { 2: [45, 225], 3: [0, 48, 226], 4: [-45, 45, 135, 225] }[count]?.[index] ?? lowEnd(place),
    corner = point(edge + 12, middle);
  const anchor = isBelow ? 'middle' : corner.x > 0 ? 'start' : 'end', y = corner.y + (corner.y > 0 ? 38 : count > 3 ? 0 : -30);
  if (!amount) return lines(corner.x, y - 20, anchor);
  return [
    beside(money(amount), corner.x, y, 50, anchor, weightOf(side.pink, 200)),
    beside(isLeast ? 'or more' : 'still owed', corner.x, y + 25, 22, anchor, 400),
  ];
}

// ---------------------------------------------------------------- a whole ring

// Where a drawing stands on the page: its middle in rem, how many rem one unit is, and its share of the extra room on a wide screen.
const standAt = ({ x, y, unit, slide }) => ({ left: (x - 420 * unit).toFixed(2), top: (y - 420 * unit).toFixed(2), wide: (840 * unit).toFixed(2), slide: slide.toFixed(3), kind: '' });

// marks: what is drawn besides the sides. under and extra are words under a shop's name.
function drawRing(sides, place, marks = {}) {
  const places = placesFor(sides.length), parts = sides.map((side, i) => drawSide(side, places.sides[i], i, sides.length));
  const names = marks.isNameless ? [] : sides.flatMap((side, i) => drawName(side.owes, places.names[i], marks));
  const isMany = sides.length > 4, unit = place.unit * (isMany ? 0.86 : 1); // beside many shops stand many words
  return {
    ...standAt({ ...place, unit }), label: describeRing(sides), kind: isMany ? 'many' : sides.some(side => side.look === 'missing') ? 'unclosed' : '',
    shapes: [...parts.flatMap(part => part.shapes), ...(marks.shapes || [])],
    words: [...parts.flatMap(part => part.words), ...names, ...(marks.words || [])],
  };
}
const nameSize = name => Math.min(44, 330 / name.length); // a long name is smaller, so it stays between two sides
const nameLook = shop => isDead(shop) ? { fill: GROUND, stroke: INK, width: 5 } : {}; // the name of a shop whose agent is dead is hollow
const cut = text => text.length > 18 ? text.slice(0, 15).trim() + '…' : text; // smaller than this nobody could read it
function drawName(shop, { x, y }, { under = {}, extra = {} }) {
  const name = short(shop), look = nameLook(shop);
  const below = isDead(shop) && under[shop] !== '' ? 'no answer' : under[shop];
  const lines = [below === undefined ? cut(shop.replace(name, '').trim()) : below, extra[shop]].filter(Boolean);
  return [
    word(name, x, y + 6, nameSize(name), { stretch: '100%', ...look }),
    ...lines.map((text, i) => word(text, x, y + 34 + i * 26, Math.min(25, 330 / text.length), { stretch: '100%', weight: below ? 700 : 400 })),
  ];
}
// The same ring in words, for somebody who cannot see it.
function describeRing(sides) {
  const silent = sides.filter(({ owes }) => isDead(owes)).map(({ owes }) => ` The agent of ${short(owes)} does not answer.`).join('');
  return sides.map(({ owes, owed, ink, pink, look, unknown, guesses }) => {
    if (look === 'missing') return `What ${short(owes)} owes ${short(owed)} cannot be seen from this desk.`;
    const known = `${look === 'at least' ? 'at least ' : ''}${pink ? money(pink) : 'nothing'}`;
    const debt = unknown
      ? 'an amount this desk cannot see'
      : look === 'undecided'
      ? `an amount nobody has decided yet, ${guesses.map(money).join(' or ')}`
      : known;
    return `${short(owes)} owes ${short(owed)} ${debt}. ${ink ? `They have finished deals worth ${money(ink)} together.` : 'They have finished no deal together.'}`;
  }).join(' ') + silent;
}

// ---------------------------------------------------------------- hands

// A signature you can see. The digits of a key bend the pen, so the same key always writes the same hand.
// It is a picture of the key, not the proof. The proof is the row of digits printed beside it.
function drawHand(key) {
  const digit = i => parseInt(key[i % key.length], 16) / 15, n = value => value.toFixed(1);
  const loops = 3 + Math.round(digit(0) * 4), slant = digit(1) * 0.9, line = [];
  let left = 0;
  for (let loop = 0; loop < loops; loop++) {
    const isTall = digit(loop + 3) > 0.62;
    const tall = loop === 0 ? 34 + digit(2) * 18 : isTall ? 26 + digit(loop + 4) * 10 : 8 + digit(loop + 5) * 9;
    const wide = 9 + digit(loop + 12) * 15, round = 3 + digit(loop + 22) * 9;
    for (let step = 0; step < 20; step++) {
      const turn = step / 20 * 2 * Math.PI, up = tall * (1 - Math.cos(turn)) / 2;
      line.push([left + wide * step / 20 + round * Math.sin(turn) + up * slant, -up]);
    }
    left += wide;
  }
  // The last stroke either runs back under the name or flies off to the right.
  const [x, y] = line.at(-1), dip = 9 + digit(40) * 10, reach = x + 30 + digit(42) * 26;
  const under = `C${n(x + 26)} ${n(y)} ${n(x + 20)} ${n(dip)} ${n(left / 2)} ${n(dip)} S-10 ${n(dip + 5)} ${n(left + 16)} ${n(dip - 7)}`;
  const away = `C${n(x + 16)} ${n(y + 10)} ${n(x + 34)} ${n(y - 14)} ${n(reach)} ${n(y - 6 - digit(43) * 16)}`;
  const across = line.map(p => p[0]), top = Math.min(...line.map(p => p[1]));
  const box = { x: Math.min(-10, ...across) - 3, y: top - 4, wide: Math.max(...across, reach) + 16, high: 28 - top };
  return {
    d: `M${line.map(([a, b]) => `${n(a)} ${n(b)}`).join('L')}${digit(41) > 0.5 ? under : away}`,
    box,
    view: `${n(box.x)} ${n(box.y)} ${n(box.wide)} ${n(box.high)}`,
  };
}
const ownerHand = shop => drawHand(deskOf(shop).owner_key); // what the shopkeeper signs with
const agentHand = shop => drawHand(deskOf(shop).key);       // what the shop's program signs its letters with
// A hand with its middle at x,y, no wider and no higher than it may be.
function placeHand({ d, box }, x, y, wide, high, color) {
  const scale = Math.min(wide / box.wide, high / box.high), right = x - (box.x + box.wide / 2) * scale, down = y - (box.y + box.high / 2) * scale;
  return shape(
    d,
    { stroke: color, width: (2.6 / scale).toFixed(2), move: `translate(${right.toFixed(1)} ${down.toFixed(1)}) scale(${scale.toFixed(3)})` },
  );
}

// ---------------------------------------------------------------- a letter on its way

// In through one gap, round inside the hole, and out through the next gap, so it never crosses a band.
// A shop that is not in this ring stands in the middle.
const LANE = 100, DOOR = 164, MIDDLE = 94;
function wayOf({ from, to }, ring) {
  const { angles } = placesFor(ring.length), a = angles[ring.indexOf(from)], b = angles[ring.indexOf(to)];
  if (a === undefined && b === undefined) return () => ({ x: 0, y: MIDDLE });
  if (a === undefined) return t => point(between(MIDDLE, DOOR, t), b);
  if (b === undefined) return t => point(between(DOOR, MIDDLE, t), a);
  const turn = (b - a + 540) % 360 - 180, straight = DOOR - LANE, round = LANE * Math.abs(turn) * Math.PI / 180, whole = round + 2 * straight;
  return t => {
    const gone = t * whole;
    if (gone < straight) return point(DOOR - gone, a);
    if (gone < straight + round) return point(LANE, a + turn * (gone - straight) / round);
    return point(LANE + gone - straight - round, b);
  };
}
// A small white sheet with its number, at the end of the line it has drawn so far. t is 0 when it leaves and 1 when it arrives.
function drawLetter(letter, t, ring) {
  const way = wayOf(letter, ring), end = way(t), steps = Array.from({ length: 61 }, (_, i) => at(way(t * i / 60)));
  return {
    shapes: [
      shape('M' + steps.join('L'), { stroke: INK, width: 4, dash: letter.isQuestion ? '9 7' : 'none' }),
      shape(`M${end.x - 34} ${end.y - 24}h68v48h-68Z`, { fill: PAPER, stroke: INK, width: 4 }),
    ],
    words: [word(String(letter.n), end.x, end.y + 12, 36)],
  };
}

// ---------------------------------------------------------------- the attacks

// The letters of a stranger, each stopped in front of the shop the stranger pretends to be.
function drawRefused(count, t) {
  const stranger = point(520, 27), shapes = [shape(arc(350, 11, 49), { stroke: INK, width: 13 })];
  const words = [word('a stranger', stranger.x, stranger.y + 46, 27, { stretch: '100%', weight: 700, kind: '' })];
  for (let i = 0; i < count; i++) {
    const stop = point(386, 30 + (i - (count - 1) / 2) * 7), gone = smooth(progress(t * (count + 1), i, 2));
    const x = between(stranger.x, stop.x, gone), y = between(stranger.y, stop.y, gone);
    shapes.push(shape(`M${at(stranger)}L${at({ x, y })}`, { stroke: INK, width: 3 }));
    if (!gone) continue;
    shapes.push(shape(`M${x - 24} ${y - 17}h48v34h-48Z`, { fill: PAPER, stroke: INK, width: 3.5 }));
    words.push(word(String(i + 1), x, y + 10, 30));
  }
  return { shapes, words };
}

// The trust a liar has lost: the black of two sides, each broken in three, falls on a heap beside the liar's name.
const HEAP = [
  { x: 310, y: 278, turn: 22 },
  { x: 306, y: 314, turn: 96 },
  { x: 304, y: 318, turn: -64 },
  { x: 310, y: 292, turn: 134 },
  { x: 306, y: 316, turn: -18 },
  { x: 312, y: 296, turn: 58 },
];
function dropInk(rupees, sideNumbers, t) {
  const pieces = sideNumbers.flatMap(side => [0, 1, 2].map(third => ({ side, third })));
  return pieces.map(({ side, third }, i) => {
    const { from, to } = THREE.sides[side], wide = (to - from) / 3, start = from + third * wide, outer = HOLE + thick(rupees);
    const middle = point((HOLE + outer) / 2, start + wide / 2), rest = HEAP[i % HEAP.length], fall = progress(t, i * 0.07, 0.65) ** 2;
    const move = `translate(${at({ x: (rest.x - middle.x) * fall, y: (rest.y - middle.y) * fall })}) rotate(${(rest.turn * fall).toFixed(1)} ${at(middle)})`;
    return shape(flatBand(HOLE, outer, start, start + wide), { fill: INK, stroke: fall ? GROUND : 'none', width: 4, move });
  });
}

// Every one of the made-up shops. A small wheel is one deal: thick black, with the shops in its gaps, like the big ring.
// The wheels lie like the seeds of a sunflower. They leave the roads to the real shops free.
function drawCrowd({ shops, deals, rupees }, roads) {
  const inner = 6, outer = 22.5;
  let ink = '', dots = '', placed = 0;
  for (let seed = 9; placed < deals; seed++) {
    const middle = point(27.2 * Math.sqrt(seed), seed * 137.508);
    if (roads.some(road => isNear(middle, road))) continue;
    const inThisDeal = Math.floor((placed + 1) * shops / deals) - Math.floor(placed * shops / deals), step = 360 / inThisDeal;
    placed++;
    for (let shop = 0; shop < inThisDeal; shop++) {
      const turn = shop * step + seed * 31, from = turn + 17, to = turn + step - 17, dot = point(16, turn);
      const place = p => at({ x: middle.x + p.x, y: middle.y + p.y });
      ink += `M${place(point(inner, from))}A${inner} ${inner} 0 0 1 ${place(point(inner, to))}L${place(point(outer, to))}A${outer} ${outer} 0 0 0 ${place(point(outer, from))}Z`;
      dots += `M${place({ x: dot.x - 3.1, y: dot.y })}a3.1 3.1 0 1 0 6.2 0a3.1 3.1 0 1 0 -6.2 0`;
    }
  }
  return { ink, dots, unitsPerRupee: (outer - inner) / rupees };
}
// Is a point nearer than 26 to the line from the middle to `end`?
function isNear(p, end) {
  const along = clamp((p.x * end.x + p.y * end.y) / (end.x ** 2 + end.y ** 2));
  return Math.hypot(p.x - end.x * along, p.y - end.y * along) < 26;
}

// ---------------------------------------------------------------- the timetable: one line for each shop, time runs to the right

// It is drawn in a box of 1000 by 400 that is stretched over the page, so x and y are parts of the whole.
const rowPart = folder => (folders().indexOf(folder) + 0.5) / folders().length;
const rowOf = shop => rowPart(folderOf(shop)) * 400;
const stroke = (d, width, dash = 'none') => ({ d, width: width + 'rem', dash });
const dotAt = (x, y, size, more) => ({ left: x / 10 + '%', top: y / 4 + '%', size: size + 'rem', round: '50%', fill: INK, ...more });
// What is 'fine' leaves the page on a phone.
const tagAt = (text, x, y, more) => ({ text, kind: 'fine', left: x / 10 + '%', top: y / 4 + '%', weight: 600, line: 'none', back: 'none', pad: '0', shift: '-50%', ...more });

// Letters take milliseconds and Claude takes seconds. So where Claude reads, the paper is folded: every fold has the same width.
const FOLD = 170;
function foldTime(start, end) {
  const folds = claudeReadings().filter(({ to }) => to <= end), folded = folds.reduce((sum, { from, to }) => sum + to - from, 0);
  const perSecond = (1000 - FOLD * folds.length) / Math.max(0.001, end - start - folded);
  const partOf = (time, { from, to }) => clamp((time - from) / (to - from));
  const x = time => folds.reduce((sum, fold) => sum + partOf(time, fold) * (FOLD - (fold.to - fold.from) * perSecond), (time - start) * perSecond);
  return { folds, x };
}
// The marks of a ruler, in seconds, but none inside a fold. Whole steps of 1, 2 or 5, about five of them.
function rulerStep(seconds) {
  const wanted = seconds / 5, ten = 10 ** Math.floor(Math.log10(wanted));
  return [1, 2, 5, 10].map(n => n * ten).find(step => step >= wanted);
}

// letters: the ones to draw. clock: how far we are. current: the letter that is being read. hasTags: every letter says its number.
function drawTimes({ view, letters, start, end, clock, current, hasTags }) {
  const { x, folds } = foldTime(start, end), foldedSeconds = folds.reduce((sum, { from, to }) => sum + to - from, 0);
  const every = Math.max(0.01, rulerStep(end - start - foldedSeconds)), lines = [], dots = [], tags = [], hits = [];
  const ruler = step => Array.from({ length: Math.floor((end - start) / step + 0.001) + 1 }, (_, i) => i * step).filter(time => !folds.some(({ from, to }) => start + time > from && start + time < to));
  const marks = (step, high) => ruler(step).map(time => `M${x(start + time).toFixed(1)} 0v${high}`).join('');
  lines.push(stroke(marks(every / 10, -8), 0.1), stroke(marks(every, -20), 0.1));

  for (const { from, to, by } of folds) {
    const middle = (x(from) + x(to)) / 2;
    lines.push(stroke(`M${middle - 7} 8L${middle - 1} -24M${middle + 1} 8L${middle + 7} -24`, 0.2));
    if (view === 'all' || nameOf(view) === by) tags.push(tagAt(`Claude reads, ${(to - from).toFixed(1)} s`, middle, rowOf(by) - 28));
  }
  for (const letter of letters.filter(one => one.time <= clock)) {
    const from = { x: x(letter.time), y: rowOf(letter.from) }, to = { x: x(letter.arrives), y: rowOf(letter.to) };
    const way = letter.isLost ? 0.5 : clamp((clock - letter.time) / Math.max(0.0001, letter.arrives - letter.time)),
      isCurrent = current && letter.n === current.n;
    const along = t => ({ x: between(from.x, to.x, t), y: between(from.y, to.y, t) });
    lines.push(stroke(`M${at(from)}L${at(along(way))}`, isCurrent ? 0.5 : 0.26, letter.isQuestion ? '0.8rem 0.55rem' : 'none'));
    const before = allLetters().findLast(other => other.to === letter.from && other.arrives <= letter.time);
    // A program that holds a letter is at work: it checks the signature, thinks and writes back. That is the thick part of its line.
    if (before && canRead(view, before)) lines.push(stroke(`M${x(before.arrives).toFixed(1)} ${from.y}H${from.x.toFixed(1)}`, 0.5));
    if (way === 1) dots.push(dotAt(to.x, to.y, 1));
    if (isCurrent) tags.push(tagAt(
      String(letter.n),
      along(Math.min(way, 0.5)).x,
      along(Math.min(way, 0.5)).y,
      { kind: '', weight: 800, line: `0.25rem solid ${INK}`, back: PAPER, pad: '0.1rem 0.7rem 0' },
    ));
    else if (hasTags) tags.push(tagLetter(letter, along(0.5), to.y > from.y, letters));
    hits.push({
      letter,
      left: Math.min(from.x, to.x) / 10 + '%',
      wide: Math.abs(to.x - from.x) / 10 + '%',
      top: Math.min(from.y, to.y) / 4 + '%',
      high: Math.abs(to.y - from.y) / 4 + '%',
      label: `Letter ${letter.n}, ${short(letter.from)} to ${short(letter.to)}: ${sayLetter(letter)}`,
    });
  }
  const labels = ruler(every).map((time, i) => ({ text: i ? time.toFixed(2) : '0 seconds', at: x(start + time) })).map(({ text, at: place }, i) => ({ text, at: place, left: place / 10 + '%', shift: i ? '-50%' : '0', weight: 500, kind: i % 2 || place > 900 ? 'fine' : '' }));
  return { lines, dots, tags, hits, x, labels };
}
// The first question and the first answer say what a dashed and a solid line mean. The others only have a number.
function tagLetter(letter, middle, goesDown, letters) {
  const isFirst = letters.find(other => other.isQuestion === letter.isQuestion) === letter;
  if (!isFirst) return tagAt(String(letter.n), middle.x + 8, middle.y - (goesDown ? 12 : -12), { shift: '0' });
  if (letter.isQuestion) return tagAt(`${letter.n}, a question`, middle.x + 20, middle.y - 16, { shift: '0' });
  return tagAt(`${letter.n}, an answer`, middle.x - 8, middle.y - 8, { shift: '-100%' });
}

// The record on the same lines: one mark for every line of the file, each tied to the one before it.
function drawRecord(record, changedLine, changedTo) {
  const x = n => 14 + (n - 1) / Math.max(1, record.length - 1) * 972, lines = [], tags = [];
  record.forEach((line, i) => {
    const before = record[i - 1];
    if (before && before.n !== changedLine) lines.push(stroke(`M${x(before.n).toFixed(1)} ${rowOf(before.who)}L${x(line.n).toFixed(1)} ${rowOf(line.who)}`, 0.26));
  });
  const dots = record.map(line => dotAt(x(line.n), rowOf(line.who), line.kind === 'deal' ? 1.9 : 1.1, { round: '0', fill: line.n === changedLine ? PINK : INK }));
  if (changedLine) tags.push(tagAt(money(changedTo), x(changedLine), rowOf(record[changedLine - 1].who) - 58, { kind: '', weight: 800 }));
  const every = Math.ceil(record.length / 30); // a long record has no room for every number
  const labels = record.filter(({ n }) => n === changedLine || (n - 1) % every === 0).map(({ n }) => ({
    text: String(n),
    left: x(n) / 10 + '%',
    shift: '-50%',
    weight: n === changedLine ? 800 : 400,
    kind: [1, changedLine, record.length].includes(n) ? '' : 'fine',
  }));
  return { lines, dots, tags, hits: [], labels };
}

// ---------------------------------------------------------------- the edges of paper

// A page pulled out of a notebook.
const NOTEBOOK_EDGE = `polygon(0 1.4%,${Array.from({ length: 24 }, (_, i) => {
  const from = (i + 0.3) / 24 * 100, to = (i + 0.75) / 24 * 100;
  return `${from}% 1.4%,${from}% 0%,${to}% 0%,${to}% 1.4%`;
}).join(',')},100% 1.4%,100% 100%,0 100%)`;
// A slip torn in two: the same rough line is the right edge of one half and the left edge of the other.
const ROUGH = [0, 1.6, -0.8, 1.1, -1.7, 0.6, 2, -0.5, 1.3, -1.4, 0.9, -0.3, 1.5];
const TEAR = ROUGH.map((rough, i) => `${(53 + rough - i * 0.35).toFixed(1)}% ${(i / 12 * 100).toFixed(1)}%`).join(',');
const TORN_HALVES = [
  { edge: `polygon(0 0,${TEAR},0 100%)`, move: 'rotate(-1.6deg)' },
  { edge: `polygon(100% 0,${TEAR},100% 100%)`, move: 'translate(1.8rem,1.2rem) rotate(2.4deg)' },
];
