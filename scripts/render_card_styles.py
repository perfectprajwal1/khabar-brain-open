#!/usr/bin/env python3
"""Render actual repository HTML card layouts as a named sample contact sheet.
No network, model, voice or GPU requests. Static samples, not fact verification.
"""
import json,sys
from pathlib import Path
from urllib.parse import quote
from playwright.sync_api import sync_playwright
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parent.parent
OUT=Path(sys.argv[1] if len(sys.argv)>1 else '/tmp/khabar-card-styles.png')
samples=[
 ('01  Count + breakdown','beats',dict(title='A count, [[explained]]',number=3,number_label='parts',number_sub='layout sample',rows=[dict(icon='heart',left='2 parts',right='first group'),dict(icon='lightning',left='1 part',right='second group')]),False),
 ('02  Cause and effect','beats',dict(title='Why the result [[happens]]',rows=[dict(icon='drop',left='The cause',right='what changes'),dict(icon='lightning',left='The effect',right='what follows')]),False),
 ('03  Mechanism / list','beats',dict(title='How the idea [[works]]',rows=[dict(icon='lightning',left='Step one',right='start here'),dict(icon='lightning',left='Step two',right='then this'),dict(icon='check-circle',left='Step three',right='the result')]),False),
 ('04  Comparison bars','compare_bars',dict(title='Compare [[two values]]',a=dict(label='Sample A',value=60),b=dict(label='Sample B',value=40),unit='units',footer='Illustrative sample values, same scale'),False),
 ('05  Ice / liquid diagram','ice_float',dict(title='A floating [[ice cube]]'),False),
 ('06  Light-travel diagram','light_travel',dict(title='Light travels [[across space]]'),False),
 ('07  Cube-stack diagram','cube_stack',dict(title='Build an idea [[in layers]]',footer='Illustrative geometry, not to scale'),False),
 ('08  Source end card','source',dict(quote='Place the checked source sentence here.',org='Source organisation',host='source.example',highlight=['checked source sentence']),True)
]
def font(n):return ImageFont.truetype(str(ROOT/'public/fonts/Mukta-ExtraBold.ttf'),n)
sheet=Image.new('RGB',(1180,2600),'#0b0606');d=ImageDraw.Draw(sheet)
d.text((40,25),'KHABAR-BRAIN / CARD STYLES',font=font(48),fill='#FFDC00')
d.text((40,88),'Actual repo layouts | approved red theme + yellow icons',font=font(27),fill='white')
with sync_playwright() as p:
 b=p.chromium.launch(headless=True)
 page=b.new_page(viewport=dict(width=1080,height=960),device_scale_factor=1)
 for i,(name,template,params,source) in enumerate(samples):
  params.update(template=template,seconds=12,kicker='LAYOUT SAMPLE',tag_icon='info-circle')
  url=(ROOT/f"assets/demo/{'source' if source else 'cards'}.html").as_uri()+'#'+quote(json.dumps(params))
  page.goto(url);page.reload();page.wait_for_timeout(100)
  page.evaluate('document.fonts.ready')
  page.evaluate('document.getAnimations().forEach(a=>{a.pause();a.currentTime=6500})')
  if template=='light_travel':page.evaluate("document.querySelector('#clk').textContent='8:20'")
  raw=page.screenshot();import io
  im=Image.open(io.BytesIO(raw)).convert('RGB').resize((540,480),Image.Resampling.LANCZOS)
  x=40+(i%2)*560;y=155+(i//2)*590
  sheet.paste(im,(x,y+45));d.text((x,y),name,font=font(30),fill='#FFDC00')
 b.close()
d.text((40,2535),'Static layout samples, not new fact checks. Diagrams not to scale.',font=font(27),fill='#F3EDE3')
OUT.parent.mkdir(parents=True,exist_ok=True);sheet.save(OUT);print(OUT)
