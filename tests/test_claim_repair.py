"""A claim that fails the bar is rewritten from its own quote once, or dropped. The gate never moves."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "validator"))
import claim_repair as cr  # noqa: E402

Q = ("A baby is born with about 300 bones. Many of them eventually fuse (grow together) to form the 206 bones "
     "that adults have")
Q2 = "A newborn has 275 to 300 bones, while most adults have 206"


def test_a_claim_that_already_passes_is_left_alone():
    c = {"id": "c3", "text": "A newborn has 275 to 300 bones, while most adults have 206.", "sources": [{"quotes": [Q2]}]}
    fixed, note = cr.repair(c, "bones")
    assert note == "already passes" and fixed["text"] == c["text"]


def test_a_claim_no_sentence_supports_is_dropped_rather_than_rewritten():
    c = {"id": "c1", "text": "A baby is born with about 300 bones, and an adult has 206.",
         "sources": [{"quotes": [Q]}, {"quotes": [Q2]}]}
    fixed, note = cr.repair(c, "bones")
    assert fixed is None
    assert "cannot be rewritten" in note


def test_a_rewrite_must_keep_the_claims_meaning_not_only_pass_the_gate():
    """Spelled-out numbers carry no digits to match on, so the overlap floor is what protects the meaning."""
    c = {"id": "c2", "text": "Babies have roughly three hundred bones and adults have two hundred and six.",
         "sources": [{"quotes": [Q]}]}
    fixed, note = cr.repair(c, "bones")
    assert fixed is None


def test_the_ledger_keeps_what_passes_and_logs_every_decision():
    claims = [{"id": "ok", "text": "A newborn has 275 to 300 bones, while most adults have 206.", "sources": [{"quotes": [Q2]}]},
              {"id": "bad", "text": "A baby is born with about 300 bones, and an adult has 206.", "sources": [{"quotes": [Q]}]}]
    kept, log = cr.repair_ledger(claims, "bones")
    assert [c["id"] for c in kept] == ["ok"]
    assert [r["id"] for r in log] == ["ok", "bad"]
    assert all(r["note"] for r in log)


def test_the_build_repairs_every_claim_not_only_pack_claims():
    """The writer paraphrases too. The repair has to run on whatever produced the wording."""
    src = (Path(__file__).resolve().parent.parent / "scripts" / "brain.py").read_text()
    assert "repair_ledger(expanded.get('claims')" in src
    # and it must not sit inside the pack-only branch
    block = src[src.index("repair_ledger(expanded.get('claims')") - 900:src.index("repair_ledger(expanded.get('claims')")]
    assert "if _pack_claims:" not in block.split("import claim_repair")[-1]


def test_a_claim_whose_numbers_are_not_in_its_quotes_is_dropped_not_reworded():
    q = "Bengal tigers number about 2500 in the wild."
    c = {"id": "c1", "text": "About 100 tigers remain in one reserve and 2500 in the wild.",
         "sources": [{"quotes": [q]}]}
    fixed, note = cr.repair(c, "tigers")
    assert fixed is None
    assert "numbers its own quotes do not" in note


def test_a_multi_source_claim_is_left_as_written():
    """The ledger checks each source separately, so a one-source rewrite cannot satisfy the other source."""
    q1 = "A baby is born with about 300 bones."
    q2 = "A newborn has 275 to 300 bones, while most adults have 206"
    c = {"id": "c1", "text": "A baby is born with about 300 bones, and an adult has 206.",
         "sources": [{"url": "u1", "quotes": [q1]}, {"url": "u2", "quotes": [q2]}]}
    kept, log = cr.repair_ledger([c], "bones")
    assert kept[0]["text"] == c["text"]
    assert "multi-source" in log[0]["note"]
