"""Shared house palette. Tint vector icons only, never footage/faces/diagrams."""
import json
from pathlib import Path
from PIL import Image
STYLE=json.loads((Path(__file__).resolve().parent.parent/'assets/reel_style.json').read_text())
def tint_icon(image):
    image=image.convert('RGBA')
    result=Image.new('RGBA',image.size,STYLE['icon'])
    result.putalpha(image.getchannel('A'))
    return result
