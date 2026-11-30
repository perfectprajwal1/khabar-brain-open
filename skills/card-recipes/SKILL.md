# Card recipes: pick the template from the kind of fact

Template `beats` (default, works for any fact): title (2 to 6 words, one [[red]] word), tag icon, optional big number with label, up to 2 rows if a number is shown (3 if not), optional stamp.
Choose by fact shape (see skills/card-design for the full picker rules; every story gets a different card type where the facts allow):
- Count ("three hearts", "four stomachs"): `counter` - big count-up number + label + sub-line. Or `beats` with number + 2 rows that split the count + stamp with the surprising why.
- Comparison ("A is heavier than B"): template `compare_bars`, two values, same unit, both in the claims, two different values required. Schema: {"template":"compare_bars","title":"...","tag_icon":"...","a":{"label":"...","value":10,"claims":["c1"]},"b":{"label":"...","value":30,"claims":["c1"]},"unit":"days","footer":"optional"}
- Position between two poles ("hard to easy", "dry to wet"): `gauge`. Schema: {"template":"gauge","title":"...","tag_icon":"...","numerator":10,"denominator":30,"label":"...","low_label":"...","high_label":"...","claims":["c1"]} - both numbers from the claims, fraction computed by code.
- Parallel facts in columns (name vs property): `table`. Schema: {"template":"table","title":"...","tag_icon":"...","columns":["where","how long"],"rows":[{"cells":["frozen","30 years"],"claims":["c1"]}]} - 2-3 columns, 1-3 rows, cells max 16 characters.
- 2-4 short parallel points ("how it survives"): `checklist`. Schema: {"template":"checklist","title":"...","tag_icon":"...","items":[{"icon":"snowflake","text":"curl into a tun","claims":["c2"]}]}
- Secret/warning/rating stamp card: `envelope`. Schema: {"template":"envelope","title":"...","tag_icon":"...","stamp":"TOP SECRET","label":"...","stamp_claims":["c3"],"characters":["paw-print","shield"]} - exactly two character icons.
- Cause and effect ("ice floats because less dense"): 2 rows (cause, effect) + stamp with the one-word reason.
- Scale or speed ("light takes 8 minutes"): `counter` number + label, or `beats` number + one row.
- Mechanism or list ("how X works"): 3 rows, no number.
Rules: every number, row and the stamp must cite claim ids and use only words and numbers supported by those claims. Stamp 1 to 3 words, at most 18 characters. No emoji, no Devanagari. If no recipe fits, use a title, a number-free row, and the stamp, nothing more.
Card JSON schema: {"template":"beats","title":"Octopus: three [[hearts]]","tag_icon":"heart","kicker":"Science fact","number":3,"number_label":"hearts","number_sub":"in one octopus","number_claims":["c1"],"rows":[{"icon":"heart","left":"2 hearts","right":"to the gills","badge":"pump","badge_icon":"lightning","claims":["c2"]}],"stamp":"COPPER BLOOD","stamp_claims":["c3"]}
