"""The writer's StageRejected handler must be able to read what it reports.

Run 49022222918, 2026-12-13 02:15 NPT: 5 of 26 reserve topics died with
    NameError("name 'chosen_hook' is not defined")
instead of the reason the writer was actually refused. `chosen_hook` and `_hook_hint` were initialised inside the
news-only block, while the `try/except StageRejected` that reads them sits inside a different conditional, so on the
reserve path the handler crashed and replaced a real refusal with a NameError. The topic was lost either way, but the
log then said nothing about why, and the recovery summary filed a crash where it should have filed a refusal.

This is a binding-order invariant, so it is checked against the real file with an AST rather than by running the
pipeline: the names the handler reads must be bound at a point that always executes before the try, never inside a
conditional the try is not itself inside.
"""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRAIN = ROOT / 'scripts' / 'brain.py'


BLOCKS = (ast.If, ast.Try, ast.For, ast.While, ast.With, ast.FunctionDef, ast.AsyncFunctionDef)


def _enclosing_chain(tree, lineno):
    """The conditional blocks that contain `lineno`, outermost first.

    Only blocks count. A plain statement at module level has an empty chain, and an assignment inside `if a:` has
    [that If]. Two statements whose chains are identical always run together.
    """
    chain = []

    def walk(node):
        for child in ast.iter_child_nodes(node):
            if not isinstance(child, BLOCKS):
                continue
            if hasattr(child, 'end_lineno') and child.lineno <= lineno <= child.end_lineno:
                chain.append(child)
                walk(child)

    walk(tree)
    return chain


def _is_prefix(short, long):
    return len(short) <= len(long) and all(a is b for a, b in zip(short, long))


def _stage_rejected_try(tree):
    """The try whose handler reads chosen_hook, which is the writer's own handler."""
    for node in ast.walk(tree):
        if not isinstance(node, ast.Try):
            continue
        for handler in node.handlers:
            if handler.type is None:
                continue
            reads = {n.id for n in ast.walk(handler) if isinstance(n, ast.Name)}
            if 'chosen_hook' in reads and 'StageRejected' in ast.dump(handler.type):
                return node, handler
    return None, None


def test_the_writer_handler_can_read_the_names_it_reports():
    tree = ast.parse(BRAIN.read_text(encoding='utf-8'))
    node, handler = _stage_rejected_try(tree)
    assert node is not None, 'the writer StageRejected handler is gone; update this test'

    reads = {n.id for n in ast.walk(handler) if isinstance(n, ast.Name)}
    guarded = {'chosen_hook', '_hook_hint'} & reads
    assert guarded == {'chosen_hook', '_hook_hint'}

    try_chain = _enclosing_chain(tree, node.lineno)
    for name in sorted(guarded):
        assignments = [n for n in ast.walk(tree)
                       if isinstance(n, ast.Assign)
                       and any(isinstance(t, ast.Name) and t.id == name for t in n.targets)
                       and n.lineno < node.lineno]
        assert assignments, '%s is never assigned before the try at line %d' % (name, node.lineno)
        # at least one binding must always run whenever the try runs: its conditional chain has to be a prefix of the
        # try's. A binding deeper than the try can be skipped, which is exactly how the NameError happened.
        safe = [n for n in assignments if _is_prefix(_enclosing_chain(tree, n.lineno), try_chain)]
        assert safe, (
            '%s is only bound inside conditionals the try at line %d is not inside (lines %s), so the handler can '
            'still crash with NameError' % (name, node.lineno, sorted(n.lineno for n in assignments)))


def test_the_handler_still_reports_the_real_reason_when_the_refusal_is_early():
    """The behaviour the invariant protects, shown on the smallest reproduction of the same shape.

    A refusal raised before the hook selection must come out as that refusal. With the names bound inside the
    conditional (the old shape) the same code raises NameError instead, which is what the pipeline did.
    """
    def run(names_outside):
        namespace = {'StageRejected': type('StageRejected', (Exception,), {})}
        source = []
        if names_outside:
            source.append('chosen_hook = None')
            source.append('_hook_hint = ""')
        source.append('try:')
        source.append('    if True:')
        source.append('        raise StageRejected("S1 thin material: 1 distinct propositions")')
        source.append('except StageRejected as exc:')
        source.append('    reported = (str(exc), chosen_hook, _hook_hint)')
        exec('\n'.join(source), namespace)
        return namespace['reported']

    reason, chosen, hint = run(True)
    assert reason == 'S1 thin material: 1 distinct propositions'
    assert chosen is None and hint == ''

    try:
        run(False)
        raise AssertionError('the old shape was expected to raise NameError')
    except NameError as exc:
        assert 'chosen_hook' in str(exc)
