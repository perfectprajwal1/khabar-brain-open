import unittest,sys,os,tempfile,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from preview_policy import split
from agnes_visuals import prepare
class PrivatePreview(unittest.TestCase):
 def test_off_keeps_rules(self):
  with patch.dict(os.environ,{'KB_PRIVATE_PREVIEW':'0'}):self.assertEqual(split(['wrong words'])[0],['wrong words'])
 def test_evidence_always_hard_even_in_preview(self):
  # pk's rule (a failed check never uploads) after GLM's 2026-12-04 audit found the
  # auto-post chain running with preview downgrades: evidence errors never downgrade.
  with patch.dict(os.environ,{'KB_PRIVATE_PREVIEW':'1'}):
   e,w=split(['claim number missing','sources share an owner group'],numeric=True,context='evidence');self.assertEqual(e,['claim number missing','sources share an owner group']);self.assertEqual(w,[])
 def test_nonnumber_evidence_also_hard_in_preview(self):
  with patch.dict(os.environ,{'KB_PRIVATE_PREVIEW':'1'}):
   e,w=split(['full ordered action unsupported','quote not found'],context='evidence');self.assertEqual(e,['full ordered action unsupported','quote not found']);self.assertEqual(w,[])
 def test_format_still_advisory_in_preview(self):
  with patch.dict(os.environ,{'KB_PRIVATE_PREVIEW':'1'}):
   e,w=split(['hook score below threshold']);self.assertEqual(e,[]);self.assertEqual(len(w),1)
 def test_agnes_creates_once_and_resumes(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'timeline.json').write_text(json.dumps({'topic_label':'Venus'}));calls=[]
   def call(path,key,payload=None):
    calls.append(path);return {'id':'task_fixture','status':'queued'} if payload else {'id':'task_fixture','status':'pending'}
   prepare(p,'fixture',call=call,sleep=lambda _:None,max_polls=1);prepare(p,'fixture',call=call,sleep=lambda _:None,max_polls=1)
   self.assertEqual(sum(x=='/v1/videos' for x in calls),1)
 def test_agnes_limit_no_retry(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'timeline.json').write_text('{}');calls=[]
   def call(*a):calls.append(a);raise RuntimeError('HTTP429')
   with self.assertRaises(RuntimeError):prepare(p,'fixture',call=call)
   self.assertEqual(len(calls),1)
