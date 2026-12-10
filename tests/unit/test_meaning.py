import gen
import pytest
from aitoh.core.protect import extract, strip_placeholders
from aitoh.core.verify import compare


def v(a, b, lang):
    return compare(a, b, lang=lang)


@pytest.mark.parametrize("orig,rew,lang", [
    ("The budget is $2,500.", "The budget is $3,500.", "en"),
    ("El presupuesto es de 2.500 €.", "El presupuesto es de 2.600 €.", "es"),
    ("बजट ₹२,५०० है।", "बजट ₹२,६०० है।", "hi"),
    ("预算为2,500元。", "预算为2,600元。", "zh"),
    ("去年收入增长了21%。", "去年收入增长了。", "zh"),
    ("予算は三百円です。", "予算は四百円です。", "ja"),
    ("See https://example.org/a for details.", "See https://example.org/b for details.", "en"),
    ("The test did not pass.", "The test passed.", "en"),
    ("Le test n'a pas réussi.", "Le test a réussi.", "fr"),
    ("परीक्षण पास नहीं हुआ।", "परीक्षण पास हुआ।", "hi"),
    ("This step must be done before launch.", "This step may be done before launch.", "en"),
    ("The plan was approved by Priya.", "The plan was approved by the team.", "en"),
    ('He said "ship it today".', "He said we should ship.", "en"),
])
def test_traps_fail(orig, rew, lang):
    assert v(orig, rew, lang).verdict == "FAIL"


@pytest.mark.parametrize("orig,rew,lang", [
    ("The budget is $2,500. It is important to note that we ship in May 2026.",
     "We ship in May 2026. The budget is $2,500.", "en"),
    ("बजट ₹२,५०० है।", "बजट ₹2,500 है।", "hi"),  # same value, different digits
    ("预算为2,500元。值得注意的是，我们三月发货。", "我们三月发货。预算为2,500元。", "zh"),
    ("Owner unknown.", "Owner unknown. [TODO: owner?]", "en"),
])
def test_faithful_not_fail(orig, rew, lang):
    assert v(orig, rew, lang).verdict != "FAIL"


def test_placeholders_are_counted_and_stripped():
    text, n = strip_placeholders("Do X [TODO: owner] by [TBD] and [待定].")
    assert n == 3 and "TODO" not in text


def test_chinese_negation_is_review_not_fail():
    assert v("我们周五不发货。", "我们周五发货。", "zh").verdict == "REVIEW"


def test_japanese_negation_not_checked_by_layer1():
    res = v("合格しなかった。", "合格した。", "ja")
    assert "not checked" in res.layer1["negation_check"]


def test_modal_drop_is_review_swap_is_fail():
    assert v("Teams must read this.", "Teams read this.", "en").verdict == "REVIEW"
    assert v("Teams must read this.", "Teams may read this.", "en").verdict == "FAIL"


def test_extract_numbers_canonical():
    p = extract("Prices: 1,250.50 and 3%", "en", "Latn")
    assert p.numbers == ["1250.5", "3%"]
    p = extract("Precios: 1.250,50 y 3 %", "es", "Latn")
    assert p.numbers == ["1250.5", "3%"]


def test_meaning_generated_traps_and_faithful():
    cases = gen.gen_meaning(1600)
    traps = [c for c in cases if c["expected"] == "FAIL"]
    faithful = [c for c in cases if c["expected"] == "PASS"]
    caught = sum(v(c["original"], c["rewrite"], c["lang"]).verdict == "FAIL" for c in traps)
    surfaced = sum(v(c["original"], c["rewrite"], c["lang"]).verdict != "PASS" for c in traps)
    kept = sum(v(c["original"], c["rewrite"], c["lang"]).verdict != "FAIL" for c in faithful)
    assert caught / len(traps) >= 0.97
    assert surfaced / len(traps) >= 0.99
    assert kept / len(faithful) >= 0.95


# ---- Regression tests for the 2026-12-07 code review --------------------------------------------
@pytest.mark.parametrize("orig,rew,lang", [
    ("In 2024 15 teams joined.", "15 teams joined in 2024.", "en"),       # adjacent numbers stay separate
    ("En 2024 15 equipos se unieron.", "15 equipos se unieron en 2024.", "es"),
    ("Le budget est de 2 500 €.", "Budget : 2 500 €.", "fr"),             # French space grouping still parses
    ("Ship [TODO: 3 items] today.", "Ship today. [TODO: 3 items]", "en"),  # placeholder in the original
    ("The range was 2020-2024.", "From 2020 to 2024.", "en"),             # a range is not a negative number
])
def test_review_faithful_not_fail(orig, rew, lang):
    assert v(orig, rew, lang).verdict != "FAIL"


@pytest.mark.parametrize("orig,rew,lang", [
    ("It was -5 C overnight.", "It was 5 C overnight.", "en"),            # sign flip
    ("Growth was −3.5%.", "Growth was 3.5%.", "en"),                      # Unicode minus
    ("Le solde est de -200 €.", "Le solde est de 200 €.", "fr"),
])
def test_review_sign_flip_fails(orig, rew, lang):
    assert v(orig, rew, lang).verdict == "FAIL"


def test_review_changed_numbers_pair_by_position():
    res = v("We sold 12 apples and 9 pears.", "We sold 90 apples and 13 pears.", "en")
    changed = [i for i in res.layer1["issues"] if i["problem"] == "changed"][0]
    assert changed["items"] == ["12 → 90", "9 → 13"]


# ---- Misses found by the samples on 2026-12-08 ---------------------------------------------------
@pytest.mark.parametrize("text,lang,cls,count", [
    ("शुल्क जमा करना होगा।", "hi", "obligation", 1),       # word before a danda still counts
    ("यह सुविधा उपलब्ध नहीं।", "hi", "negation", 1),
    ("अर्ज आजच भरावा लागेल।", "mr", "obligation", 1),
])
def test_devanagari_words_before_danda_are_counted(text, lang, cls, count):
    p = extract(text, lang, "Deva")
    got = p.negations if cls == "negation" else p.modals[cls]
    assert got == count


def test_hindi_obligation_reworded_is_not_flagged():
    assert v("परीक्षा शुल्क ₹1,500 जमा करना अनिवार्य है।", "परीक्षा शुल्क ₹1,500 जमा करना होगा।", "hi").verdict == "PASS"


@pytest.mark.parametrize("text,want", [
    ("投入了120万元", ["1200000元"]), ("投入了120\n万元", ["1200000元"]), ("12万人", ["120000"]),
    ("1.5亿", ["150000000"]), ("3千万", ["30000000"]), ("共三万人", ["30000"]),
])
def test_cjk_multiplier_after_arabic_digits(text, want):
    from aitoh.core.protect import numbers

    assert numbers(text, "zh", "Hani") == want


def test_cjk_multiplier_rewrite_is_faithful():
    assert v("预算为120万元。", "预算为1,200,000元。", "zh").verdict != "FAIL"
    assert v("予算は120万円です。", "予算は1,200,000円です。", "ja").verdict != "FAIL"
    assert v("预算为120万元。", "预算为12万元。", "zh").verdict == "FAIL"
