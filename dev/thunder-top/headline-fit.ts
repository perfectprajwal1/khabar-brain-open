// Static fact-card headline fit. The visual below the headline starts at
// visualTop = max(405, headlineBottom + 16), and the stock box is a fixed
// 410px tall centred in what remains. A headline taller than the floor shrinks
// that area under 410px, flex centring pushes the stock box up over the text,
// and the bottom line is clipped behind it (202-char Lumbini claim, 2026-12-03).
// Pick the largest size from the ladder whose estimated height keeps at least
// 410px free below the headline. Words are never dropped, only shrunk.
export const HEADLINE_MAX_H = 270; // px; 160 offset + 16 gap + 270 leaves >= 424px for the 410px visual
export const HEADLINE_LINE_W = 930; // matches the headline maxWidth in KhabarTopPanel
const AVG_CHAR_EM = 0.55; // conservative Arial bold average advance incl. -2.4 tracking
const WORD_GAP = 18; // matches columnGap in the Headline component
const LINE_HEIGHT = 1.02; // matches the headline lineHeight in KhabarTopPanel
const LADDER = [77, 64, 56, 48, 42, 36, 30, 26, 22, 18];

// Greedy word-wrap estimate of the rendered headline height in px.
export function estimatedHeadlineHeight(title: string, size: number): number {
  const words = title.split(/\s+/).filter(Boolean);
  const charW = size * AVG_CHAR_EM;
  let lines = 1, used = 0;
  for (const word of words) {
    const ww = word.length * charW;
    if (used > 0 && used + WORD_GAP + ww > HEADLINE_LINE_W) { lines += 1; used = ww; }
    else used = used > 0 ? used + WORD_GAP + ww : ww;
  }
  return lines * size * LINE_HEIGHT;
}

export function headlineFontSize(title: string): number {
  // Legacy size bands stay the starting point; only over-tall titles step down.
  const start = title.length > 84 ? 56 : title.length > 66 ? 64 : 77;
  let size = start;
  for (const s of LADDER) {
    if (s > start) continue;
    size = s;
    if (estimatedHeadlineHeight(title, s) <= HEADLINE_MAX_H) break;
  }
  return size;
}
