import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'scripts'))
import pick_fact, json
d = json.loads(pick_fact.PACK.read_text()); ids = {f['id'] for f in d.get('facts', d)}
r = pick_fact.pick(); assert {i for _, i in r} == ids
r2 = pick_fact.pick([r[0][1]]); assert r2[0][1] != r[0][1]   # a used fact is not picked again
print('OK pick_fact')
