# Motion rules (card spec, in-house, 2026-11-23)

1. Hook movement starts within 80 ms. No intro animation.
2. Words reveal 35 to 45 ms apart, a short line done within 350 ms.
3. Icon pop 240 to 280 ms, scale 0.78 to 1.06 to 1, spring ease-out.
4. Stagger chips and rows 50 to 70 ms, at most 3 at once.
5. A warning icon pulses once for 180 ms. No blinking.
6. Number count-up 550 to 700 ms, then hold 800 ms or more.
7. Stamp slam 280 to 320 ms, starts high and tilted, settles near scale 1, hold 450 ms or more.
8. SVG stroke draw 350 to 450 ms, with other motion still.
9. No endless loops, no mixing icon styles, no glow on everything. One idea per screen, elements accumulate.
Implemented in assets/demo/cards.html. The model never writes timings; it only fills the card spec.
