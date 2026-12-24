import numpy as np

from masar import names
from masar.network import Census


def city() -> Census:
    rows = [
        ("المعادى الجديده", "El Maadi El Gededa", "قسم البساتين", 90_000),
        ("معادى السرايات", "Maadi El Sarayat", "قسم المعادى", 26_000),
        ("المعادى الخبيرى", "", "قسم المعادى", 40_000),
        ("كفر كعبيش", "Kafr Kaabish", "قسم الاهرام", 270_000),
        ("جاردن سيتى", "Garden City", "قسم قصر النيل", 7_000),
    ]
    n, en, d, people = zip(*rows, strict=True)
    none = np.zeros(len(rows))
    return Census(
        np.array(n), np.array(en), np.array(d), np.array(["Cairo"] * len(rows)),
        np.array(people, float), none, none, none, [],
    )  # fmt: skip


def first(text):
    c = city()
    hits = names.search(c, text)
    return str(c.name[hits[0]]) if hits else None


def test_letters_people_write_differently_match():
    assert names.plain("أُكْتُوبَر") == names.plain("اكتوبر")
    assert names.plain("  المعادى ") == names.plain("المعادي")
    assert names.plain("السيدة") == names.plain("السيده")


def test_a_district_comes_before_parts_of_names():
    assert first("المعادي") == "المعادى الخبيرى"  # the largest area of the district
    assert first("Maadi") == "المعادى الخبيرى"


def test_an_exact_area_comes_first():
    assert first("معادى السرايات") == "معادى السرايات"
    assert first("Garden City") == "جاردن سيتى"


def test_what_people_say_for_a_place():
    assert first("الهرم") == "كفر كعبيش"
    assert first("Tahrir") == first("وسط البلد") == "جاردن سيتى"


def test_nothing_matches_nothing():
    assert first("") is None
    assert first("Alexandria") is None


def test_every_name_people_say_leads_to_a_district():
    known = {names.plain(n) for pair in names.DISTRICTS.items() for n in pair}
    assert {names.plain(v) for v in names.SAID.values()} <= known
