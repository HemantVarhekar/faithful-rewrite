"""Image re-read checks that need no OCR: wrapped-line merging, leftover text, OCR number confusions.

Cases come from the 1,000-image run on 2026-12-10, where every drawn image was right but OCR misread a
symbol, and one French title kept its unedited second line."""

from aitoh.adapters.image import cjk_punct, fix_ocr_digits, leftover_text, missing_numbers, wrap_continuations

TITLE = {"id": 1, "text": "L'énergie renouvelable : une approche", "box": [70, 70, 866, 115]}
TITLE_2 = {"id": 2, "text": "globale", "box": [70, 130, 226, 175]}
BULLET_1 = {"id": 3, "text": "Dans le monde d'aujourd'hui, l'innovation joue", "box": [97, 205, 785, 235]}
BULLET_2 = {"id": 4, "text": "Optimiser les processus.", "box": [97, 265, 710, 295]}


def test_wrapped_title_line_is_merged():
    assert wrap_continuations([TITLE], [TITLE_2, BULLET_1]) == [2]


def test_wrapped_line_with_overlapping_ocr_boxes():
    # real OCR boxes from samples/bulk/image/0005.png: descenders make the two lines' boxes overlap
    title = [{"id": 1, "text": "L'énergie renouvelable", "box": [64, 65, 555, 126]},
             {"id": 2, "text": "une", "box": [581, 75, 667, 115]},
             {"id": 3, "text": "approche", "box": [663, 65, 876, 130]}]
    rest = [{"id": 4, "text": "globale", "box": [61, 120, 234, 186]},
            {"id": 5, "text": "Dans le monde d'aujourd'hui, l'innovation joue un rôle crucial", "box": [95, 203, 787, 239]}]
    assert wrap_continuations(title, rest) == [4]


def test_next_bullet_is_not_a_continuation():
    # same left edge and height, but a bullet gap apart
    assert wrap_continuations([BULLET_1], [BULLET_2]) == []


def test_line_ending_a_sentence_is_not_continued():
    done = dict(TITLE, text="L'énergie renouvelable.")
    assert wrap_continuations([done], [TITLE_2]) == []


def test_three_line_wrap():
    third = {"id": 9, "text": "et durable", "box": [70, 190, 260, 235]}
    assert wrap_continuations([TITLE], [third, TITLE_2]) == [2, 9]


def test_leftover_old_text_is_found():
    left = leftover_text(["L'énergie renouvelable : une approche", "globale"],
                         ["L'énergie renouvelable : où en est-on"],
                         ["L'énergie renouvelable", "où en est-on", "globale"])
    assert left == ["globale"]


def test_light_edit_is_not_leftover():
    assert leftover_text(["Optimiser les processus de manière efficace et durable."],
                         ["Optimiser les processus de manière durable."],
                         ["Optimiser les processus de manière durable"]) == []


def test_o_for_zero_only_inside_numbers():
    assert fix_ocr_digits("On l'a | Budget 48 00O € | 48,OOO円") == "On l'a | Budget 48 000 € | 48,000円"


def test_ocr_confusions_are_forgiven():
    assert missing_numbers("Budget : 48 000 €", "Budget | 48 00O €", "fr") == []
    assert missing_numbers("予算：48,000円", "予算: | 48,OOO円", "ja") == []
    # ₹ read as २ joins the number; zeros read as Devanagari ०
    assert missing_numbers("बजट: ₹1,20,000", "बजटः २1,२०,०००", "hi") == []
    # and a comma read as a space
    assert missing_numbers("बजेट: ₹7,500", "बजेटः २७ ५००", "mr") == []
    # ₹ read as ३ (hi slide 0034) and as the letter र (mr slide 0075)
    assert missing_numbers("बजट: ₹48,000", "बजटः ३४8,०००", "hi") == []
    assert missing_numbers("बजेट: ₹1,20,000", "बजेटः र1,२0,०००", "mr") == []
    assert missing_numbers("Presupuesto: 48.000 €", "Presupuesto: 48.000 €", "es") == []
    # comma and period mixed up before a three-digit group, as on zh slides 0079 and 0175
    assert missing_numbers("预算：7,250元", "预算:  7.250元", "zh") == []
    assert missing_numbers("预算：7,250元", "预算:  7,.250元", "zh") == []
    assert missing_numbers("Presupuesto: 48.000 €", "Presupuesto: 48,000 €", "es") == []


def test_changed_numbers_still_missing():
    assert missing_numbers("Budget: $45,800", "Budget: $48,500", "en") == ["$45800"]
    assert missing_numbers("बजट: ₹1,20,000", "बजटः २1,२५,०००", "hi") == ["₹120000"]
    assert missing_numbers("बजेट: ₹7,500", "बजेटः २८ ५००", "mr") == ["₹7500"]
    assert missing_numbers("बजट: ₹48,000", "बजटः ३४9,०००", "hi") == ["₹48000"]
    # without a ₹ in the intended text, a leading ३ stays a digit
    assert missing_numbers("बजट: 48,000", "बजटः ३४8,०००", "hi") == ["48000"]
    # a dropped digit is not forgiven at this level; the 2x re-read handles it
    assert missing_numbers("预算：48,000元", "预算:  48,00元", "zh") == ["48000元"]
    # a separator mix-up is forgiven, a changed digit next to it is not
    assert missing_numbers("预算：7,250元", "预算:  7.350元", "zh") == ["7250元"]
    assert missing_numbers("Budget: $7,250", "Budget: $7.25", "en") == ["$7250"]


def test_cjk_punctuation_restored_for_size_measuring():
    # OCR gives ASCII punctuation; the line in the image is full-width, so the reference must be too
    assert cjk_punct("预算:  120万元") == "预算：120万元"
    assert cjk_punct("值得注意的是, 团队需要") == "值得注意的是，团队需要"
    assert cjk_punct("予算: 12,500円") == "予算：12,500円"
    assert cjk_punct("会议 10:30 开始") == "会议 10:30 开始"
    assert cjk_punct("Budget: 48,000") == "Budget: 48,000"
