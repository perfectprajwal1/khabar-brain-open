"""Safety checks for animation files before they are used: no scripts, no external content."""
import json
import xml.etree.ElementTree as ET

SVG_TAGS = {'svg', 'g', 'path', 'circle', 'ellipse', 'rect', 'line', 'polyline', 'polygon', 'title'}
BAD_VALUE_PARTS = ('url(', 'javascript:', 'http:', 'https:', 'data:')


def safe_svg(raw):
    root = ET.fromstring(raw)
    for el in root.iter():
        if el.tag.split('}')[-1] not in SVG_TAGS:
            raise ValueError('SVG element not permitted')
        for name, value in el.attrib.items():
            if name.lower().startswith('on') or any(p in value.lower() for p in BAD_VALUE_PARTS):
                raise ValueError('External/active SVG content')
    return raw.decode()


def _no_expressions(node):
    if isinstance(node, dict):
        if isinstance(node.get('x'), str):
            raise ValueError('Lottie expression not supported')
        for v in node.values():
            _no_expressions(v)
    elif isinstance(node, list):
        for v in node:
            _no_expressions(v)


def validate(raw, fmt):
    if fmt == 'svg':
        safe_svg(raw)
        return
    data = json.loads(raw)
    if not all(k in data for k in ('layers', 'fr', 'ip', 'op')):
        raise ValueError('Invalid Lottie')
    if any(a.get('p') or a.get('u') for a in data.get('assets', [])):
        raise ValueError('External/image assets not supported')
    _no_expressions(data)
