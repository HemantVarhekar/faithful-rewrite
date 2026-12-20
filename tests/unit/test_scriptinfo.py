import gen
import pytest
from aitoh.core.scriptinfo import (
    cjk_numeral_value,
    dominant_script,
    english_variant,
    identify,
    normalize_digits,
    split_sentences,
)
from conftest import has_raw


@pytest.mark.parametrize("text,code", [
    ("The quick brown fox jumps over the lazy dog and this is the test of it.", "en"),
    ("The colour of the theatre centre was grey, and the programme was cancelled.", "en-GB"),
    ("The color of the theater center was gray, and the program was canceled.", "en-US"),
    ("यह एक परीक्षण है और इसमें कोई समस्या नहीं है।", "hi"),
    ("हे एक चाचणी आहे आणि यामध्ये काही अडचण नाही. मला हे खूप आवडले आहे.", "mr"),
    ("मेक्सिकोमध्ये स्पॅनिश बोलली जाते का? टॉम आणि मेरी तुम्हाला त्रास देत आहेत का?", "mr"),
    ("हमारे साथ आओ। आज ११ अक्टूबर है।", "hi"),
    ("Este es un texto de prueba y no hay ningún problema con el sistema.", "es"),
    ("Ceci est un texte de test et il n'y a pas de problème avec le système.", "fr"),
    ("Este é um texto de teste e não há nenhum problema com o sistema.", "pt"),
    ("这是一个测试文本，系统没有任何问题。", "zh"),
    ("これはテストのテキストです。システムに問題はありません。", "ja"),
    ("yeh plan theek hai lekin abhi bahut kaam baaki hai aur deadline kal hai", "hi-Latn"),
    ("he kaam khup chan aahe ani mala te aavadla, pan ata vel nahi", "mr-Latn"),
])
def test_identify_targets(text, code):
    assert identify(text)["code"] == code


def test_identify_empty_and_unknown():
    assert identify("")["code"] == "und"
    assert identify("12345 !!!")["script"] == "Zyyy"


def test_scripts_generated():
    cases = gen.gen_scripts(2000)
    ok = sum(dominant_script(c["text"])[0] == c["expected"] for c in cases)
    assert ok / len(cases) >= 0.99


def test_digits_generated_all_systems():
    cases = gen.gen_digits(3000)
    assert all(normalize_digits(c["text"]) == c["expected"] for c in cases)


def test_digits_ascii_fast_path():
    assert normalize_digits("abc 123") == "abc 123"


def test_cjk_numerals_generated():
    cases = gen.gen_cjk_numerals(3000)
    assert all(cjk_numeral_value(c["text"]) == c["expected"] for c in cases)


@pytest.mark.parametrize("s,v", [("三百二十五", 325), ("一万二千", 12000), ("二〇二四", 2024), ("十", 10),
                                 ("十五", 15), ("两千", 2000), ("一亿", 100000000)])
def test_cjk_numeral_examples(s, v):
    assert cjk_numeral_value(s) == v


def test_cjk_numeral_rejects_non_numeral():
    assert cjk_numeral_value("一些") is None


@pytest.mark.parametrize("text,lang,n", [
    ('Dr. Smith arrived at 3.30 p.m. today. He said "hello!" Then left. Prices rose 3.5% e.g. in food.', "en", 4),
    ("यह पहला वाक्य है। यह दूसरा है॥ और तीसरा?", "hi", 3),
    ("今日は晴れです。明日は雨です！本当？", "ja", 3),
    ("M. Dupont est arrivé. Il a dit : « bonjour ! » Puis il est parti.", "fr", 3),
    ("La Sra. García llegó. ¿Vienes? Sí.", "es", 3),
])
def test_split_examples(text, lang, n):
    assert len(split_sentences(text, lang)) == n


@pytest.mark.skipif(not has_raw("tatoeba"), reason="run tools/fetch_data.py tatoeba")
def test_english_variant_generated():
    cases = gen.gen_en_variant(2000)
    ok = sum(english_variant(c["text"])[0] == c["expected"] for c in cases)
    assert ok / len(cases) >= 0.95


@pytest.mark.skipif(not has_raw("tatoeba"), reason="run tools/fetch_data.py tatoeba")
def test_sentence_split_tatoeba():
    cases = gen.gen_sentence_docs(1600)
    ok = sum(len(split_sentences(c["text"], c["lang"])) == c["expected"] for c in cases)
    assert ok / len(cases) >= 0.98


@pytest.mark.skipif(not has_raw("tatoeba"), reason="run tools/fetch_data.py tatoeba")
def test_langid_tatoeba():
    cases = gen.gen_langid(1600)
    ok = sum(str(identify(c["text"])["code"]).split("-")[0] == c["expected"] for c in cases)
    assert ok / len(cases) >= 0.95
