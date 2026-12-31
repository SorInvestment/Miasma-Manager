// Automatic graphics. It aims for 60 frames per second: sharpness goes first, then the reflections.
// When there is time to spare, it tries to get them back.

// work: how long a frame takes compared to the best one.
export const STEPS = [
  { scale: 1, light: false, work: 1 },
  { scale: 0.85, light: false, work: 0.78 },
  { scale: 0.7, light: false, work: 0.6 },
  { scale: 0.85, light: true, work: 0.48 },
  { scale: 0.7, light: true, work: 0.36 },
  { scale: 0.55, light: true, work: 0.26 },
];
const LAST = STEPS.length - 1;

/** Skip a frame on fast screens: drawing 144 pictures per second only makes the laptop hot. */
export const tooSoon = (seconds) => seconds < 0.0095;

export class Quality {
  /** step: where to start. tick: the seconds between two pictures of this screen. */
  constructor(step = 0, tick = 1 / 60) {
    this.step = Math.min(Math.max(step, 0), LAST);
    this.goal = Math.max(1 / 55, tick * 1.1); // a 50 Hz screen can never show 60
    this.wait = 6; // seconds of good speed before trying a better step
    this.good = 0;
    this.slow = 0;
    this.gaps = [];
  }

  /** Count a frame that took this many seconds. Returns true when the step changed. */
  frame(seconds) {
    this.gaps.push(Math.min(seconds, 0.5));
    const total = this.gaps.reduce((sum, gap) => sum + gap, 0);
    if (total < 1 || this.gaps.length < 4) return false;
    // One hiccup says nothing about the speed, so leave out the slowest frames.
    const kept = this.gaps.sort((a, b) => a - b).slice(0, Math.ceil(this.gaps.length * 0.9)), mean = kept.reduce((sum, gap) => sum + gap, 0) / kept.length;
    this.gaps = [];
    if (mean <= this.goal) {
      this.slow = 0;
      this.good += total;
      if (this.good > 4) this.trying = false;
      if (this.good < this.wait || this.step === 0) return false;
      this.trying = true;
      return this.go(this.step - 1);
    }
    this.slow++;
    if (this.step === LAST || (this.slow < 2 && mean < 0.05)) return false;
    if (this.trying) {
      // The better step was too much. Go back, and wait longer before the next try.
      this.trying = false;
      this.wait = Math.min(this.wait * 2, 300);
      return this.go(this.step + 1);
    }
    const enough = STEPS.findIndex(({ work }, i) => i > this.step && (mean * work) / STEPS[this.step].work <= 1 / 60);
    return this.go(enough < 0 ? LAST : enough);
  }

  go(step) {
    Object.assign(this, { step, good: 0, slow: 0 });
    return true;
  }
}
