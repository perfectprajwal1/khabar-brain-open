// Spoken-word title motion. It preserves the sentence, font, colour and layout.
export function titleWordMotion(frame: number, fps: number, onset: number) {
  const age = frame - Math.round(onset * fps);
  if (age < 0) return {opacity: 0, scale: 0.62, lift: 0, rotation: 0};
  const t = age / fps;
  // Visible on the very first frame, overshoot once, then settle without looping.
  const scale = t < 0.14 ? 0.62 + 0.46 * t / 0.14 : t < 0.3 ? 1.08 - 0.08 * (t - 0.14) / 0.16 : 1;
  return {opacity: 1, scale, lift: -Math.abs(Math.sin(t * 12)) * Math.exp(-t * 8) * 8,
    rotation: Math.sin(t * 17) * Math.exp(-t * 9) * 2};
}
