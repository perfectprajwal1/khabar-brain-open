import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/'scripts'))
from motion_scene import validate
s=dict(version=1,title='Topic',theme='red-gradient',claims=['c1'],beats=[dict(line=1,trigger='word',asset='heart',preset='iconPop',claims=['c1'],label='Short')],source=dict(publisher='Fixture',url='https://example.invalid',quote='Test'))
w=[dict(w='word',line=1,start=1)]
assert validate(s,w,10)
for change in [dict(title='x'*71),dict(theme='other'),dict(source={})]:
 try:validate(dict(s,**change),w,10)
 except ValueError:pass
 else:raise AssertionError(change)
for change in [dict(asset='not-real'),dict(label='x'*161),dict(preset='countUp',meaningful_progression=True),dict(preset='strikeThrough')]:
 try:validate(dict(s,beats=[dict(s['beats'][0],**change)]),w,10)
 except ValueError:pass
 else:raise AssertionError(change)
print('OK scene validation, long labels, unknown icon, source, counter and strike guards')
