"""Every script must at least parse: a stray indentation in compose_split.py killed a whole join run
(48700617525) at the last step, after the GPU work was already paid for."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_every_script_parses():
    broken = []
    for path in sorted((ROOT / 'scripts').glob('*.py')):
        try:
            ast.parse(path.read_text(encoding='utf-8'))
        except SyntaxError as exc:
            broken.append('%s:%s %s' % (path.name, exc.lineno, exc.msg))
    assert not broken, 'scripts that do not parse: ' + '; '.join(broken)


def test_every_engine_module_parses():
    broken = []
    for path in sorted((ROOT / 'engine').glob('*.py')):
        try:
            ast.parse(path.read_text(encoding='utf-8'))
        except SyntaxError as exc:
            broken.append('%s:%s %s' % (path.name, exc.lineno, exc.msg))
    assert not broken, 'engine modules that do not parse: ' + '; '.join(broken)
