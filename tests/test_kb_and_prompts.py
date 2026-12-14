from pathlib import Path

import pytest

from helpdesk.assistant import KB_DIR
from helpdesk.kb import Retriever, Section, load_sections, stem, tokenize
from helpdesk.models import REFUSAL, load_prompt


def test_tokenize_drops_stopwords_and_stems():
    assert tokenize("How do I connect to the VPN?") == ["connect", "vpn"]
    assert stem("connecting") == stem("connected") == stem("connects") == "connect"
    assert stem("bus") == "bus"          # too short to strip


def test_sections_have_unique_ids_and_skip_the_readme():
    sections = load_sections(KB_DIR)
    ids = [s.id for s in sections]
    assert len(ids) == len(set(ids)) > 40
    assert not any(s.doc.lower() == "readme" for s in sections)
    assert "vpn#the-vpn-won-t-connect" in ids


def test_bm25_prefers_rare_words_and_shorter_sections():
    secs = [Section("a#x", "a", "A", "printer printer toner"),
            Section("b#x", "b", "B", "printer laptop"),
            Section("c#x", "c", "C", "laptop laptop laptop laptop laptop laptop laptop vpn")]
    r = Retriever(secs)
    # "vpn" appears in one section only, so it is worth more than "printer" (in two)
    assert r.idf["vpn"] > r.idf["printer"]
    assert r.search("printer")[0][0].id == "a#x"
    assert r.search("vpn")[0][0].id == "c#x"
    assert r.search("the and of") == []      # only stopwords: nothing to match


@pytest.mark.parametrize("q, doc", [
    ("VPN certificate error", "vpn"),
    ("reset my password", "passwords-mfa"),
    ("guest wifi voucher for a visitor", "wifi"),
    ("collect my print job with my badge", "printing"),
])
def test_retrieval_finds_the_right_article(q, doc):
    hits = Retriever(load_sections(KB_DIR)).search(q, 3)
    assert doc in {s.doc for s, _ in hits}


def test_every_prompt_loads_and_fills_in_question_and_articles():
    hits = [(Section("vpn#connect", "vpn", "VPN > Connect", "Open the app."), 5.0)]
    for name in ("v1", "v2", "v3"):
        p = load_prompt(name)
        system, user = p.render("Why?", hits)
        assert system and "Why?" in user and 'id="vpn#connect"' in user and "Open the app." in user
        assert "{context}" not in user and "{question}" not in user


def test_grounded_prompts_use_the_exact_refusal_the_grader_checks_for():
    for name in ("v2", "v3"):
        assert REFUSAL in load_prompt(name).system
    assert "ESCALATE:" in load_prompt("v3").system and "5555" in load_prompt("v3").system


def test_unknown_prompt_is_an_error():
    with pytest.raises(FileNotFoundError):
        load_prompt("v99")
