import pytest

from patdl.resolve import PubRef, parse, parse_many


def test_bare_pn():
    r = parse("CN120638382A")
    assert r == PubRef("CN", "120638382", "A")
    assert r.pn == "CN120638382A"
    assert r.ref_type == "docdb"
    assert r.ops_ref == "CN.120638382.A"


def test_lowercase_and_two_char_kind():
    assert parse("ep1000000b1") == PubRef("EP", "1000000", "B1")


def test_docdb_dotted():
    assert parse("CN.120638382.A") == PubRef("CN", "120638382", "A")


def test_no_kind_code_uses_epodoc():
    r = parse("CN120638382")
    assert r.kc is None
    assert r.ref_type == "epodoc"
    assert r.ops_ref == "CN120638382"


def test_espacenet_url():
    url = ("https://worldwide.espacenet.com/patent/search/family/096974018/"
           "publication/CN120638382A?q=pn%3DCN120638382A")
    assert parse(url) == PubRef("CN", "120638382", "A")


def test_espacenet_url_pn_query_only():
    assert parse("https://worldwide.espacenet.com/patent/search?q=pn%3DUS2024123456A1") == \
        PubRef("US", "2024123456", "A1")


def test_garbage_raises():
    with pytest.raises(ValueError):
        parse("not-a-patent")
    with pytest.raises(ValueError):
        parse("https://worldwide.espacenet.com/patent/search?q=hello")


def test_parse_many_mixed_separators():
    refs = parse_many("CN120638382A, EP1000000B1\nUS2024123456A1")
    assert [r.pn for r in refs] == ["CN120638382A", "EP1000000B1", "US2024123456A1"]
