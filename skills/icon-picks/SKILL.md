# Icon picks

One family only: Phosphor Icons, fill weight (MIT, assets/icons/phosphor/, licence file kept). The model may pick only names from this list: heart, shield, warning, lightbulb, star, lightning, flame, snowflake, sun, drop, moon, check-circle, info, screencast, paw-print, bone, magnifying-glass, bank, device-mobile, lock-key.
Topic to icon: body or animal heart = heart; bones = bone; animal = paw-print; heat or fire = flame; cold or ice = snowflake; sunlight or light = sun; water or blood = drop; electricity or lightning = lightning; danger or limit = warning; idea or reason = lightbulb; checked fact = check-circle; night or sleep = moon; search or discovery = magnifying-glass.
A hero 3D asset (3dicons.co, CC0) only when a fact deserves it, and check that asset's licence first. Not used yet. Backups if Phosphor lacks a shape: IconPark, Material Symbols (Apache 2.0), line-md (MIT). Never scrape LottieFiles. Never use brand logos.

## Full local fill library
Use one visual style: 1,512 Phosphor-fill SVGs (MIT, licence retained). `assets/icons/phosphor-index.json` is the icon allowlist and keyword index; `scripts/icon_index.py:pick(phrase)` returns ranked local names using explicit niche aliases and filename tokens. Give it the key phrase, not the entire script. Validate any writer-proposed icon name against that allowlist before rendering. No hit means `info`, not an invented asset. Keyword matches are suggestions, not proof of conceptual fit; inspect the rendered icon in context. Do not mix Tabler/Lucide outline icons into this fill style by default.
