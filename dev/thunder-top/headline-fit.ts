// Static fact-card headline fit. The visual below the headline starts at
// visualTop = max(405, headlineBottom + 16), and the stock box is a fixed
// 410px tall centred in what remains. A headline taller than the floor shrinks
// that area under 410px, flex centring pushes the stock box up over the text,
// and the bottom line is clipped behind it (202-char Lumbini claim, 2026-12-03).
// Pick the largest size from the ladder whose estimated height keeps at least
// 410px free below the headline. Words are never dropped, only shrunk.
export const HEADLINE_MAX_H = 270; // px; 160 offset + 16 gap + 270 leaves >= 424px for the 410px visual
// pk 2026-12-10 via main: a card with no clip is a TEXT card, so the type may own the frame
// instead of leaving two thirds of it empty. Same fitter, bigger budget, no decoration.
export const ROOMY_MAX_H = 740; // px; the bare text card has 960 - 130 - 90 = 740 usable
// main 2026-12-10 frame review: type that fills the panel edge to edge reads as a wall and leaves no
// room for a sticker, so a bare card caps lower than the budget it is allowed to use.
export const ROOMY_MAX_SIZE = 96;
export const HEADLINE_LINE_W = 930; // matches the headline maxWidth in KhabarTopPanel
const AVG_CHAR_EM = 0.55; // conservative Arial bold average advance incl. -2.4 tracking
// pk 2026-12-10 via main ('Let's post nepali'): a Devanagari headline is set in Mukta, whose clusters run
// wider than Latin at the same size, and it is set with near-zero tracking because matras collide at -2.4.
// The fitter has to know which script it is fitting, or a Nepali title overflows the band it was sized for.
const AVG_CHAR_EM_DEVANAGARI = 0.62;
export function isDevanagari(text: string): boolean { return /[\u0900-\u097F]/.test(text || ''); }
export function headlineTracking(text: string): number { return isDevanagari(text) ? -0.6 : -2.4; }
const WORD_GAP = 18; // matches columnGap in the Headline component
const LINE_HEIGHT = 1.02; // matches the headline lineHeight in KhabarTopPanel
const LADDER = [124, 112, 104, 96, 88, 77, 64, 56, 48, 42, 36, 30, 26, 22, 18];

// Greedy word-wrap estimate of the rendered headline height in px.
export function estimatedHeadlineHeight(title: string, size: number): number {
  const words = title.split(/\s+/).filter(Boolean);
  const charW = size * (isDevanagari(title) ? AVG_CHAR_EM_DEVANAGARI : AVG_CHAR_EM);
  let lines = 1, used = 0;
  for (const word of words) {
    const ww = word.length * charW;
    if (used > 0 && used + WORD_GAP + ww > HEADLINE_LINE_W) { lines += 1; used = ww; }
    else used = used > 0 ? used + WORD_GAP + ww : ww;
  }
  return lines * size * LINE_HEIGHT;
}

export function headlineFontSize(title: string, roomy = false): number {
  // Legacy size bands stay the starting point; only over-tall titles step down.
  const start = roomy
    ? Math.min(ROOMY_MAX_SIZE, title.length > 120 ? 104 : title.length > 84 ? 112 : 124)
    : (title.length > 84 ? 56 : title.length > 66 ? 64 : 77);
  const maxH = roomy ? ROOMY_MAX_H : HEADLINE_MAX_H;
  let size = start;
  for (const s of LADDER) {
    if (s > start) continue;
    size = s;
    if (estimatedHeadlineHeight(title, s) <= maxH) break;
  }
  return size;
}

// pk 2026-12-11 via main: "one line, most of the frame empty" is what made the text cards read as boring. On a
// text card the type now fills the width in two or three lines: the largest ladder size whose wrap is 2-3 lines
// and still fits the card's height budget. Long titles keep the same fitter and simply land lower on the ladder.
export const FILL_MAX_SIZE = 168;
export function fillHeadlineSize(title: string): number {
  const words = title.split(/\s+/).filter(Boolean);
  const minLines = words.length >= 3 ? 2 : 1;
  for (const s of LADDER) {
    if (s > FILL_MAX_SIZE) continue;
    const h = estimatedHeadlineHeight(title, s);
    const lines = Math.ceil(h / (s * LINE_HEIGHT));
    if (lines < minLines || lines > 3) continue;
    if (h <= ROOMY_MAX_H) return s;
  }
  return 22;
}
