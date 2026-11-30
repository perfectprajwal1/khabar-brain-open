"""Measure encoded preview audio; reject true-peak/loudness failures."""
import json,re,subprocess,sys
from pathlib import Path

def assess(text):
 # ebur128's final summary reports decoded encoded audio, not filter intent.
 summaries=text.split('Summary:')
 if len(summaries)<2:return {'ok':False,'reason':'Missing audio measurement summary'}
 s=summaries[-1]
 i=re.search(r'I:\s*([+-]?[0-9.]+) LUFS',s)
 p=re.search(r'Peak:\s*([+-]?[0-9.]+) dBFS',s)
 if not i or not p:return {'ok':False,'reason':'Missing finite loudness/peak measurement'}
 loud=float(i[1]);peak=float(p[1])
 return {'ok':-19<=loud<=-17 and peak<=-1.5,'integrated_lufs':loud,'true_peak_dbfs':peak,'limits':{'integrated_lufs':[-19,-17],'max_true_peak_dbfs':-1.5}}

if __name__=='__main__':
 p=Path(sys.argv[1]);r=subprocess.run(['ffmpeg','-hide_banner','-i',str(p),'-af','ebur128=peak=true','-f','null','-'],capture_output=True,text=True,check=True)
 result=assess(r.stderr);p.with_suffix('.audio-qc.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
 if not result['ok']:raise SystemExit('Encoded preview audio QC failed')
