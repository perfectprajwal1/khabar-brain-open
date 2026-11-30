#!/usr/bin/env python3
"""Emit a reviewer report, never infer semantics from provider tags.
Usage: review_broll.py REQUEST.json REPORT.json
Request fields: clauses, words, candidates, duration, topic.
"""
import json,sys
from pathlib import Path
from broll_policy import plan,media_metadata
request=json.loads(Path(sys.argv[1]).read_text())
for c in request['candidates']:
    try:
        m=media_metadata(c['path']);c['media']=m
        if not m['portrait_crop_ok'] or not m['frame_rate_ok']:c['frames_reviewed']=False
        if c.get('file_hash')!=m['file_hash']:c['rights_reviewed']=False
    except Exception:c['frames_reviewed']=False
report=plan(request['clauses'],request['words'],request['candidates'],request['duration'],request.get('topic','general'))
report['detector_limits']='Face/text/logo/entity/direction/flash judgments require explicit reviewed checks; unverified checks reject. No model detector is installed or claimed.'
Path(sys.argv[2]).write_text(json.dumps(report,indent=2));print('Accepted',len(report['clips']),'of',len(request['candidates']))
