// The voices of the agents. voices.py made them once and wrote voices/list.js, so nobody asks Cartesia here.
// They say only what stands on the screen: letters that the agents really sent, in the page's words, and what is on a slip.
// A sentence that has no saved voice, such as one with another number, stays silent.

// The switch. The page shows it and turns it. This computer remembers it.
const sound = Vue.reactive({ isOn: true });
try {
  sound.isOn = localStorage.getItem('debt-ring-sound') !== 'off';
  Vue.watch(() => sound.isOn, isOn => localStorage.setItem('debt-ring-sound', isOn ? 'on' : 'off'));
} catch { /* a browser can forbid this. Then the sound is on after every refresh */ }

const savedVoices = typeof VOICES === 'undefined' ? {} : VOICES; // without list.js everybody is silent
let speaking = null; // the player we hear now. There is only this one, so two sentences never overlap
let waiting = 0;     // the timer of a sentence that lets the one before it finish

// A player for every saved voice, loaded before it is needed, so that a voice begins at once.
const players = {};
for (const said in savedVoices) players[said] = new Audio(savedVoices[said].file);
// Safari lets a player speak later on only if it was touched during a press. So the first press on the page touches them all.
addEventListener('click', () => Object.values(players).forEach(player => player.paused && player.load()), { once: true, capture: true });

// How many seconds this sentence takes, or 0 if nobody will be heard: there is no saved voice, or the sound is off.
function secondsOf(name, sentence) {
  const voice = savedVoices[`${name}: ${sentence}`];
  return voice && sound.isOn ? voice.seconds : 0;
}

// Say it now. Gives back how many seconds it takes, so that the picture can wait for the voice.
function speak(name, sentence) {
  const seconds = secondsOf(name, sentence), player = players[`${name}: ${sentence}`];
  // Safari begins every sentence a little late. So the one before may still be at its last words. Those it may finish.
  const left = speaking && !speaking.paused ? speaking.duration - speaking.currentTime : 0;
  const isFinishing = left > 0 && left < 1;
  if (!isFinishing) hush();
  clearTimeout(waiting);
  if (seconds && isFinishing) waiting = setTimeout(begin, left * 1000, player);
  else if (seconds) begin(player);
  return seconds;
}

function begin(player) {
  hush();
  speaking = player;
  player.currentTime = 0;
  player.play().catch(() => {}); // before the first press a browser refuses, and a file can be missing. Then it is silent
}

// Silence, at once.
function hush() {
  clearTimeout(waiting);
  if (speaking) speaking.pause();
}
