"""How much material each fact carries, so enrichment has a list and a number."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import pack_enrichment as pe  # noqa: E402


def _fact(fid, claims=(), quotes=()):
    return {"id": fid, "topic": fid,
            "claims": [{"id": "c%d" % i, "text": t} for i, t in enumerate(claims)],
            "sources": [{"org": "x", "url": "u", "quotes": list(quotes)}]}


def test_source_quotes_count_as_propositions():
    f = _fact("a", claims=["wombats shape cubes in the intestine"],
              quotes=["Wombats are the only known animal with cubed poop"])
    assert len(pe.propositions(f)) == 2


def test_a_claim_restating_another_counts_once():
    f = _fact("b", claims=["wood frogs freeze solid", "wood frogs freeze solid"])
    assert len(pe.propositions(f)) == 1


def test_the_shortfall_names_the_topic_and_how_much_it_needs():
    f = _fact("c", claims=["one", "two"], quotes=["three"])
    row = pe.shortfall(f)
    assert row["have"] == 3 and row["required"] == pe.REQUIRED and row["short"] == pe.REQUIRED - 3


def test_the_plan_sorts_the_shortest_first_and_counts_ready_topics():
    pack = {"facts": [_fact("rich", claims=["a1", "a2", "a3"], quotes=["a4", "a5", "a6"]),
                      _fact("thin", claims=["b1"])]}
    p = pe.plan(pack)
    assert p["facts"] == 2 and p["ready"] == 1 and p["short"] == 1
    assert p["rows"][0]["id"] == "thin"
