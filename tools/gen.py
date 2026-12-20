"""Deterministic test-case generators (seeded). Each returns a list of dicts with an expected label.

Used by tools/eval.py (full runs, >=10,000 cases per category) and tests/ (small samples in CI).
Human text comes from data/raw (tools/fetch_data.py); everything else is generated here.
"""

from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
LANGS = ["en", "hi", "mr", "es", "fr", "pt", "zh", "ja"]
NO_SPACE = {"zh", "ja"}


# --------------------------------------------------------------------------------------
# Raw corpora
# --------------------------------------------------------------------------------------
def tatoeba(lang: str) -> List[str]:
    p = RAW / "tatoeba" / f"{lang}.txt"
    return [s for s in p.read_text(encoding="utf-8").splitlines() if s.strip()] if p.exists() else []


def wikipedia(lang: str) -> List[str]:
    p = RAW / "wikipedia" / f"{lang}.jsonl"
    if not p.exists():
        return []
    return [json.loads(ln)["text"] for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]


def _detok(s: str) -> str:
    s = re.sub(r" ([.,!?;:%)\]])", r"\1", s)
    s = re.sub(r"([(\[$]) ", r"\1", s)
    s = re.sub(r" (n't|'s|'re|'ve|'ll|'d|'m)\b", r"\1", s)
    s = s.replace(" - ", "-").replace("` `", '"').replace("' '", '"')
    return re.sub(r"\s+", " ", s).strip()


def _unescape(s: str) -> str:
    """HC3 stores some line breaks as a literal backslash + n. Normalise both AI and human sides so a
    dataset artifact cannot become a 'tell'."""
    return s.replace(chr(92) + "n", "\n").replace(chr(92) + "t", " ")


def hc3(lang: str) -> Dict[str, List[str]]:
    p = RAW / "hc3" / f"{lang}.jsonl"
    human, ai = [], []
    if not p.exists():
        return {"human": human, "ai": ai}
    for ln in p.read_text(encoding="utf-8").splitlines():
        row = json.loads(ln)
        for h in row.get("human_answers") or []:
            h = _unescape(h or "")
            if h and len(h) > 150:
                human.append(_detok(h) if lang == "en" else h.strip())
        for a in row.get("chatgpt_answers") or []:
            a = _unescape(a or "")
            if a and len(a) > 150:
                ai.append(a.strip())
    return {"human": human, "ai": ai}


def coling(name: str) -> List[dict]:
    """One COLING 2025 slice from tools/fetch_data.py (en-gpt4o, en-human, zh-ai, ...). Empty if not fetched."""
    p = RAW / "coling2025" / f"{name}.jsonl"
    if not p.exists():
        return []
    return [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]


def stdlib_chunks(n: int, seed: int = 1) -> List[str]:
    """Human-written code: top-level functions/classes from the Python stdlib copy."""
    rng = random.Random(seed)
    chunks: List[str] = []
    for p in sorted((RAW / "code_human").glob("*.py")):
        src = p.read_text(encoding="utf-8")
        parts = re.split(r"\n(?=def |class |async def )", src)
        chunks += [c for c in parts[1:] if 6 <= c.count("\n") <= 120]
    rng.shuffle(chunks)
    return chunks[:n]


# --------------------------------------------------------------------------------------
# 1. Scripts
# --------------------------------------------------------------------------------------
SCRIPT_SAMPLES = {
    "Latn": "abcdefghijklmnopqrstuvwxyzéèàçñüöäß", "Cyrl": "абвгдеёжзийклмнопрстуфхцчшщыэюя",
    "Grek": "αβγδεζηθικλμνξοπρστυφχψω", "Arab": "ابتثجحخدذرزسشصضطظعغفقكلمنهوي", "Hebr": "אבגדהוזחטיכלמנסעפצקרשת",
    "Deva": "अआइईउऊएऐओऔकखगघचछजझटठडढतथदधनपफबभमयरलवशसह", "Beng": "অআইঈউঊএঐওঔকখগঘচছজঝটঠডঢতথদধনপফবভম",
    "Guru": "ਅਆਇਈਉਊਏਐਓਔਕਖਗਘਚਛਜਝਟਠਡਢਤਥਦਧਨਪਫਬਭਮ", "Gujr": "અઆઇઈઉઊએઐઓઔકખગઘચછજઝટઠડઢતથદધનપફબભમ",
    "Orya": "ଅଆଇଈଉଊଏଐଓଔକଖଗଘଚଛଜଝଟଠଡଢତଥଦଧନପଫବଭମ", "Taml": "அஆஇஈஉஊஎஏஐஒஓஔகஙசஞடணதநபமயரலவழளறன",
    "Telu": "అఆఇఈఉఊఎఏఐఒఓఔకఖగఘచఛజఝటఠడఢతథదధనపఫబభమ", "Knda": "ಅಆಇಈಉಊಎಏಐಒಓಔಕಖಗಘಚಛಜಝಟಠಡಢತಥದಧನಪಫಬಭಮ",
    "Mlym": "അആഇഈഉഊഎഏഐഒഓഔകഖഗഘചഛജഝടഠഡഢതഥദധനപഫബഭമ", "Sinh": "අආඇඈඉඊඋඌඑඒඓඔඕඖකඛගඝඞචඡජඣ",
    "Thai": "กขฃคฅฆงจฉชซฌญฎฏฐฑฒณดตถทธนบปผฝพฟภมยรลวศษสหฬอฮ", "Laoo": "ກຂຄງຈສຊຍດຕຖທນບປຜຝພຟມຢຣລວຫອຮ",
    "Mymr": "ကခဂဃငစဆဇဈညဋဌဍဎဏတထဒဓနပဖဗဘမယရလဝသဟဠအ", "Geor": "აბგდევზთიკლმნოპჟრსტუფქღყშჩცძწჭხჯჰ",
    "Armn": "աբգդեզէըթժիլխծկհձղճմյնշոչպջռսվտրցւփքօֆ", "Ethi": "ሀሁሂሃሄህሆለሉሊላሌልሎሐሑሒሓሔሕሖመሙሚማሜምሞ",
    "Khmr": "កខគឃងចឆជឈញដឋឌឍណតថទធនបផពភមយរលវសហឡអ", "Olck": "ᱚᱛᱜᱝᱞᱟᱠᱡᱢᱣᱤᱥᱦᱧᱨᱩᱪᱫᱬᱭᱮᱯᱰᱱᱲᱳᱴᱵᱶᱷ",
    "Mtei": "ꯀꯁꯂꯃꯄꯅꯆꯇꯈꯉꯊꯋꯌꯍꯎꯏꯐꯑꯒꯓꯔꯕꯖꯗꯘꯙꯚ", "Hani": "的一是不了人我在有他这中大来上国个到说们为子和你地出道也时年",
    "Jpan": "あいうえおかきくけこさしすせそたちつてとアイウエオカキクケコ日本語学校先生", "Kore": "가나다라마바사아자차카타파하한국어학교선생님",
}


def gen_scripts(n: int, seed: int = 11) -> List[dict]:
    rng = random.Random(seed)
    keys = sorted(SCRIPT_SAMPLES)
    out = []
    for _ in range(n):
        sc = rng.choice(keys)
        alpha = SCRIPT_SAMPLES[sc]
        words = ["".join(rng.choice(alpha) for _ in range(rng.randint(2, 7))) for _ in range(rng.randint(3, 12))]
        sep = "" if sc in ("Hani", "Jpan", "Thai", "Laoo", "Khmr", "Mymr") and rng.random() < 0.5 else " "
        text = sep.join(words)
        if sc == "Jpan":  # make sure kana is present (otherwise it is legitimately Han)
            text = "の" + text + "です"
        if rng.random() < 0.3:
            text += f" {rng.randint(0, 9999)}, ({rng.choice(['!', '?', '.'])})"
        out.append({"text": text, "expected": sc})
    return out


# --------------------------------------------------------------------------------------
# 2. Digits and CJK numerals
# --------------------------------------------------------------------------------------
DIGIT_ZEROS = [0x0660, 0x06F0, 0x07C0, 0x0966, 0x09E6, 0x0A66, 0x0AE6, 0x0B66, 0x0BE6, 0x0C66, 0x0CE6, 0x0D66,
               0x0DE6, 0x0E50, 0x0ED0, 0x0F20, 0x1040, 0x17E0, 0x1810, 0x1946, 0x19D0, 0x1B50, 0x1BB0, 0x1C40,
               0x1C50, 0xA8D0, 0xA900, 0xA9D0, 0xAA50, 0xABF0, 0xFF10]


def gen_digits(n: int, seed: int = 12) -> List[dict]:
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        zero = rng.choice(DIGIT_ZEROS)
        num = str(rng.randint(0, 10**rng.randint(1, 9)))
        native = "".join(chr(zero + int(d)) for d in num)
        out.append({"text": f"x {native} y", "expected": f"x {num} y", "zero": hex(zero)})
    return out


_CN = "零一二三四五六七八九"


def to_cjk(num: int) -> str:
    """Render an integer < 10^12 as a Chinese numeral (standard reading)."""
    if num == 0:
        return "零"

    def four(x: int) -> str:
        s, zero = "", False
        for unit, div in (("千", 1000), ("百", 100), ("十", 10), ("", 1)):
            d = x // div % 10
            if d:
                if zero:
                    s += "零"
                    zero = False
                s += _CN[d] + unit
            elif s:
                zero = True
        return s

    parts = []
    for unit, div in (("亿", 10**8), ("万", 10**4), ("", 1)):
        chunk = num // div % 10000 if div < 10**8 else num // div
        if chunk:
            parts.append(four(chunk) + unit)
        elif parts:
            parts.append("零")
    s = "".join(parts)
    s = re.sub("零+", "零", s).rstrip("零")
    return s[1:] if s.startswith("一十") else s


def gen_cjk_numerals(n: int, seed: int = 13) -> List[dict]:
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        v = rng.randint(1, 10**rng.randint(1, 11))
        out.append({"text": to_cjk(v), "expected": v})
    return out


# --------------------------------------------------------------------------------------
# 3. Sentence splitting and language ID (Tatoeba ground truth: one sentence per line)
# --------------------------------------------------------------------------------------
def _single_sentence(s: str, lang: str) -> bool:
    inner = s[:-1]
    if lang in NO_SPACE:
        return not re.search(r"[。！？]", inner)
    if re.search(r"[।॥]", inner):
        return False
    return not re.search(r"[.!?…](?:[\"'”»)]*)\s+\S", inner)


def gen_sentence_docs(n: int, seed: int = 14) -> List[dict]:
    rng = random.Random(seed)
    per = n // len(LANGS) + 1
    out = []
    for lang in LANGS:
        pool = [s for s in tatoeba(lang) if _single_sentence(s, lang) and s[-1:] in ".!?。！？।"]
        for _ in range(per):
            k = rng.randint(2, 8)
            sents = rng.sample(pool, k)
            joiner = "" if lang in NO_SPACE else " "
            out.append({"lang": lang, "text": joiner.join(sents), "expected": k})
    return out[:n] if len(out) >= n else out


def gen_langid(n: int, seed: int = 15) -> List[dict]:
    rng = random.Random(seed)
    per = n // len(LANGS) + 1
    out = []
    for lang in LANGS:
        pool = tatoeba(lang)
        wiki = wikipedia(lang)
        for i in range(per):
            if wiki and i % 4 == 0:
                para = rng.choice(wiki)
                text = para[:400]
            else:
                text = (" " if lang not in NO_SPACE else "").join(rng.sample(pool, rng.randint(2, 4)))
            out.append({"lang": lang, "text": text, "expected": lang})
    return out[:n]


US_GB = [("color", "colour"), ("favorite", "favourite"), ("honor", "honour"), ("center", "centre"),
         ("theater", "theatre"), ("analyze", "analyse"), ("defense", "defence"), ("traveled", "travelled"),
         ("canceled", "cancelled"), ("gray", "grey"), ("jewelry", "jewellery"), ("behavior", "behaviour"),
         ("neighbor", "neighbour"), ("catalog", "catalogue"), ("aluminum", "aluminium"), ("labor", "labour")]
_FRAMES = ["The {w} was mentioned twice in the meeting.", "We talked about the {w} again yesterday.",
           "Nobody expected the {w} to matter this much.", "Her note about the {w} was short.",
           "I asked him about the {w} after lunch."]


def gen_en_variant(n: int, seed: int = 16) -> List[dict]:
    rng = random.Random(seed)
    pool = tatoeba("en")
    out = []
    for i in range(n):
        variant = "en-US" if i % 2 == 0 else "en-GB"
        k = rng.randint(1, 3)
        words = [p[0] if variant == "en-US" else p[1] for p in rng.sample(US_GB, k)]
        base = rng.sample(pool, rng.randint(1, 3))
        extra = [rng.choice(_FRAMES).format(w=w) for w in words]
        sents = base + extra
        rng.shuffle(sents)
        out.append({"text": " ".join(sents), "expected": variant})
    return out


# --------------------------------------------------------------------------------------
# 4. Meaning traps
# --------------------------------------------------------------------------------------
FACT_TEMPLATES = {
    "en": ["The order of {num} units ships on {month} {day}.", "Revenue grew {pct} last year.",
           "See {url} for details.", "The plan was approved by {name}.", "This step must be done before launch."],
    "es": ["El pedido de {num} unidades sale el {day} de {month}.", "Los ingresos crecieron un {pct} el año pasado.",
           "Consulte {url} para más detalles.", "El plan fue aprobado por {name}.", "Este paso debe hacerse antes del lanzamiento."],
    "fr": ["La commande de {num} unités part le {day} {month}.", "Le chiffre d'affaires a progressé de {pct} l'an dernier.",
           "Voir {url} pour les détails.", "Le plan a été approuvé par {name}.", "Cette étape doit être faite avant le lancement."],
    "pt": ["O pedido de {num} unidades sai em {day} de {month}.", "A receita cresceu {pct} no ano passado.",
           "Veja {url} para detalhes.", "O plano foi aprovado por {name}.", "Esta etapa deve ser feita antes do lançamento."],
    "hi": ["{num} इकाइयों का ऑर्डर {day} {month} को भेजा जाएगा।", "पिछले साल आय {pct} बढ़ी।",
           "विवरण के लिए {url} देखें।", "{name} ने योजना को मंज़ूरी दी।", "यह कदम लॉन्च से पहले करना अनिवार्य है।"],
    "mr": ["{num} नगांची ऑर्डर {day} {month} रोजी पाठवली जाईल.", "गेल्या वर्षी उत्पन्न {pct} वाढले.",
           "तपशीलासाठी {url} पहा.", "{name} यांनी योजनेला मंजुरी दिली.", "हा टप्पा लाँचपूर्वी करणे अनिवार्य आहे."],
    "zh": ["{num}件的订单将于{month}{day}日发货。", "去年收入增长了{pct}。", "详情请见{url}。",
           "{name}批准了该计划。", "上线前必须完成这一步。"],
    "ja": ["{num}個の注文は{month}{day}日に出荷されます。", "昨年の売上は{pct}増加しました。", "詳細は{url}をご覧ください。",
           "{name}が計画を承認しました。", "この手順は公開前に完了しなければならない。"],
}
MONTHS = {"en": ["January", "February", "March", "April", "June", "July", "August", "September", "October"],
          "es": ["enero", "febrero", "marzo", "abril", "junio", "julio", "agosto", "septiembre"],
          "fr": ["janvier", "février", "avril", "juin", "juillet", "septembre", "octobre"],
          "pt": ["janeiro", "fevereiro", "março", "abril", "junho", "julho", "agosto", "setembro"],
          "hi": ["जनवरी", "फरवरी", "मार्च", "अप्रैल", "जून", "जुलाई", "अगस्त"],
          "mr": ["जानेवारी", "फेब्रुवारी", "मार्च", "एप्रिल", "जून", "जुलै", "ऑगस्ट"],
          "zh": ["1月", "2月", "3月", "4月", "6月", "7月"], "ja": ["1月", "2月", "3月", "4月", "6月", "7月"]}
NAMES = ["Priya", "Carlos", "Amélie", "João", "Rahul", "Sofia", "Kenji", "Wei", "Anita", "Lucas"]
NAMES_NATIVE = {"hi": ["प्रिया", "राहुल"], "mr": ["प्रिया", "राहुल"], "zh": ["王伟", "李娜"], "ja": ["田中", "佐藤"]}
NEG_DROP = {  # (with negation, without) - a fact flips
    "en": [("The test did not pass.", "The test passed."), ("We will not ship on Friday.", "We will ship on Friday.")],
    "es": [("La prueba no pasó.", "La prueba pasó."), ("No enviaremos el viernes.", "Enviaremos el viernes.")],
    "fr": [("Le test n'a pas réussi.", "Le test a réussi."), ("Nous ne livrerons pas vendredi.", "Nous livrerons vendredi.")],
    "pt": [("O teste não passou.", "O teste passou."), ("Não vamos enviar na sexta.", "Vamos enviar na sexta.")],
    "hi": [("परीक्षण पास नहीं हुआ।", "परीक्षण पास हुआ।"), ("हम शुक्रवार को नहीं भेजेंगे।", "हम शुक्रवार को भेजेंगे।")],
    "mr": [("चाचणी यशस्वी झाली नाही.", "चाचणी यशस्वी झाली."), ("आम्ही शुक्रवारी पाठवणार नाही.", "आम्ही शुक्रवारी पाठवणार.")],
    "zh": [("测试没有通过。", "测试通过了。"), ("我们周五不发货。", "我们周五发货。")],
}
MODAL_SWAP = {  # obligation -> possibility
    "en": ("This step must be done before launch.", "This step may be done before launch."),
    "es": ("Este paso debe hacerse antes del lanzamiento.", "Este paso puede hacerse antes del lanzamiento."),
    "fr": ("Cette étape doit être faite avant le lancement.", "Cette étape peut être faite avant le lancement."),
    "pt": ("Esta etapa deve ser feita antes do lançamento.", "Esta etapa pode ser feita antes do lançamento."),
    "hi": ("यह कदम लॉन्च से पहले करना अनिवार्य है।", "यह कदम लॉन्च से पहले किया जा सकता है।"),
    "mr": ("हा टप्पा लाँचपूर्वी करणे अनिवार्य आहे.", "हा टप्पा लाँचपूर्वी करू शकतो."),
    "zh": ("上线前必须完成这一步。", "上线前可以完成这一步。"),
    "ja": ("この手順は公開前に完了しなければならない。", "この手順は公開前に完了してもよい。"),
}
FILLERS = {"en": ["It is worth noting that this matters. ", "In short, "], "es": ["Cabe destacar que esto importa. "],
           "fr": ["Il convient de noter que cela compte. "], "pt": ["Vale ressaltar que isso importa. "],
           "hi": ["यह ध्यान देने योग्य है। "], "mr": ["हे लक्षात घेण्यासारखे आहे. "], "zh": ["值得一提的是，"],
           "ja": ["ちなみに、"]}
NATIVE_DIGITS = {"hi": 0x0966, "mr": 0x0966}


def _native(num: str, lang: str, rng: random.Random) -> str:
    z = NATIVE_DIGITS.get(lang)
    if z and rng.random() < 0.5:
        return "".join(chr(z + int(d)) if d.isdigit() else d for d in num)
    return num


def _fact_doc(lang: str, rng: random.Random) -> Dict[str, str]:
    num = f"{rng.randint(2, 99_999):,}" if lang not in ("es", "fr", "pt") else f"{rng.randint(2, 99_999):,}".replace(",", ".")
    vals = {"num": _native(num, lang, rng), "month": rng.choice(MONTHS[lang]), "day": str(rng.randint(1, 28)),
            "pct": f"{rng.randint(2, 95)}%", "url": f"https://example.org/{rng.choice(['plan', 'docs', 'q3'])}/{rng.randint(1, 999)}",
            "name": rng.choice(NAMES_NATIVE.get(lang, NAMES))}
    filler = tatoeba(lang)
    carrier = rng.choice(filler) if filler else ""
    facts = [t.format(**vals) for t in FACT_TEMPLATES[lang]]
    sep = "" if lang in NO_SPACE else " "
    return {"facts": facts, "carrier": carrier, "vals": vals, "sep": sep}


def gen_meaning(n: int, seed: int = 17) -> List[dict]:
    """Mixed traps (expected FAIL) and faithful rewrites (expected not FAIL), balanced per language."""
    rng = random.Random(seed)
    out: List[dict] = []
    kinds = ["number_change", "number_drop", "month_change", "url_change", "entity_drop", "negation_drop",
             "modal_swap", "faithful_filler", "faithful_reorder", "faithful_placeholder"]
    i = 0
    while len(out) < n:
        lang = LANGS[i % len(LANGS)]
        kind = kinds[(i // len(LANGS)) % len(kinds)]
        i += 1
        d = _fact_doc(lang, rng)
        facts, sep, vals = d["facts"], d["sep"], d["vals"]
        original = sep.join([d["carrier"]] + facts)
        rew = list(facts)
        expected = "FAIL"
        if kind == "number_change":
            old = vals["num"]
            new = old[:-1] + ("7" if old[-1:] != "7" else "3") if old[-1:].isascii() else old[:-1] + ("७" if old[-1] != "७" else "३")
            rew[0] = rew[0].replace(old, new, 1)
        elif kind == "number_drop":
            rew[1] = FILLERS[lang][0].strip() if lang != "zh" else "收入增长了。"
        elif kind == "month_change":
            others = [m for m in MONTHS[lang] if m != vals["month"]]
            rew[0] = rew[0].replace(vals["month"], rng.choice(others), 1)
        elif kind == "url_change":
            rew[2] = rew[2].replace(vals["url"], vals["url"] + "0", 1)
        elif kind == "entity_drop":
            if lang in ("zh", "ja", "hi", "mr"):  # no capitalisation: entity check is Latin-only; use number drop
                rew[0] = rew[0].replace(vals["num"], "", 1)
            else:
                rew[3] = rew[3].replace(vals["name"], {"en": "the team", "es": "el equipo", "fr": "l'équipe", "pt": "a equipe"}[lang], 1)
        elif kind == "negation_drop":
            if lang == "ja":  # morphological negation: layer 1 cannot see it -> use a modal swap instead
                rew[4] = MODAL_SWAP["ja"][1]
            else:
                pos, negless = rng.choice(NEG_DROP[lang])
                original = sep.join([d["carrier"]] + facts + [pos])
                rew = rew + [negless]
        elif kind == "modal_swap":
            rew[4] = MODAL_SWAP[lang][1]
        elif kind == "faithful_filler":
            rew = [rng.choice(FILLERS[lang]) + rew[0]] + rew[1:]
            expected = "PASS"
        elif kind == "faithful_reorder":
            rng.shuffle(rew)
            expected = "PASS"
        elif kind == "faithful_placeholder":
            rew = rew + ["[TODO: owner?]"]
            expected = "PASS"
        rewrite = sep.join([d["carrier"]] + rew)
        out.append({"lang": lang, "kind": kind, "original": original, "rewrite": rewrite, "expected": expected})
    return out


# --------------------------------------------------------------------------------------
# 5. Code (AI-style generated vs human stdlib)
# --------------------------------------------------------------------------------------
_OPS = [("total", "sum of the values", "total = sum(values)"), ("count", "number of items", "count = len(items)"),
        ("result", "result list", "result = []"), ("data", "data dictionary", "data = {}"),
        ("max_value", "maximum value", "max_value = max(values)"), ("name", "user name", "name = user.get('name')")]


def gen_code_ai(n: int, seed: int = 18) -> List[dict]:
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        fn = rng.choice(["process_data", "calculate_total", "load_users", "parse_config", "fetch_items",
                         "clean_records", "build_report", "send_email"])
        lines = [f"def {fn}(values, items, user):"]
        tells = rng.sample(["narrate", "steps", "hedge", "attribution", "emoji", "docstring", "except"], k=rng.randint(2, 4))
        if "docstring" in tells:
            lines.append(f'    """This function is used to {fn.replace("_", " ")}."""')
        if "attribution" in tells:
            lines.append("    # Generated by ChatGPT")
        for j, (var, desc, stmt) in enumerate(rng.sample(_OPS, 4), start=1):
            if "steps" in tells:
                lines.append(f"    # Step {j}: {desc}")
            elif "narrate" in tells:
                lines.append(f"    # Calculate the {var.replace('_', ' ')}")
            lines.append(f"    {stmt}")
        if "hedge" in tells:
            lines.append("    # In a real application, you might need to adjust this logic")
        if "except" in tells:
            lines += ["    try:", "        result.append(total)", "    except Exception:", "        pass"]
        if "emoji" in tells:
            lines.append('    print("✅ Done processing!")')
        lines.append("    return result")
        out.append({"text": "\n".join(lines) + "\n", "expected": "rewrite", "tells": tells})
    return out


def _brace_end(lines: List[str], start: int) -> int:
    """Index of the line that closes the block opened at or after lines[start]; -1 if it never closes."""
    depth, opened = 0, False
    for k in range(start, min(len(lines), start + 200)):
        code = re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`[^`]*`|//.*$', "", lines[k])
        if not opened and ";" in code.split("{")[0]:
            return -1  # an abstract or interface method: declared, no body
        depth += code.count("{") - code.count("}")
        opened = opened or "{" in code
        if opened and depth <= 0:
            return k
    return -1


def _with_leading_comment(lines: List[str], start: int) -> int:
    """Move start up over the Javadoc/JSDoc, line comments and annotations right above a declaration."""
    k = start
    while k > 0 and re.match(r"^\s*(/\*\*?|\*|//|@\w)", lines[k - 1]):
        k -= 1
    return k


def _chunks_from(src: str, starts: re.Pattern[str]) -> List[str]:
    lines = src.splitlines()
    out = []
    i = 0
    while i < len(lines):
        if starts.match(lines[i]):
            end = _brace_end(lines, i)
            if end > i:
                top = _with_leading_comment(lines, i)
                ind = len(lines[i]) - len(lines[i].lstrip())
                body = [ln[ind:] if ln[:ind].strip() == "" else ln.lstrip() for ln in lines[top:end + 1]]
                if 6 <= len(body) <= 120:
                    out.append("\n".join(body) + "\n")
                i = end + 1
                continue
        i += 1
    return out


_JAVA_METHOD = re.compile(r"^ {4,}(?!(?:return|new|throw|else|case|assert)\b)(?:(?:public|protected|private|static|final|synchronized|abstract|native|default)\s+)*"
                          r"(?:<[^>]+>\s+)?[\w.<>\[\],?][\w.<>\[\],? ]*\s+\w+\s*\([^;]*$")
_JS_FUNC = re.compile(r"^(?:export\s+(?:default\s+)?)?(?:async\s+)?function\s*\*?\s*\w+\s*\(|"
                      r"^(?:export\s+)?(?:const|let|var)\s+\w+\s*=\s*(?:async\s+)?(?:function\b|\([^)]*\)\s*=>|\w+\s*=>)|"
                      r"^[\w$]+(?:\.[\w$]+)+\s*=\s*(?:async\s+)?function\b")


def _capped(chunks_by_src: Dict[str, List[str]], n: int, seed: int, cap: int) -> List[str]:
    """At most cap chunks per source, duplicates removed, shuffled; so no one library sets the style."""
    rng = random.Random(seed)
    seen, pool = set(), []
    for src in sorted(chunks_by_src):
        got = chunks_by_src[src]
        rng.shuffle(got)
        kept = 0
        for c in got:
            key = re.sub(r"\s+", " ", c).strip()
            if key in seen or kept >= cap:
                continue
            seen.add(key)
            pool.append(c)
            kept += 1
    rng.shuffle(pool)
    return pool[:n]


def java_chunks(n: int, seed: int = 41, cap: int = 6) -> List[str]:
    """Human-written Java: methods (with their Javadoc) from the JDK class library copy."""
    by_file: Dict[str, List[str]] = {}
    for p in sorted((RAW / "code_human_java").glob("*.java")):
        by_file[p.name] = _chunks_from(p.read_text(encoding="utf-8"), _JAVA_METHOD)
    return _capped(by_file, n, seed, cap)


def js_chunks(n: int, seed: int = 42, cap: int = 30) -> List[str]:
    """Human-written JavaScript: top-level functions (with their JSDoc) from hand-written npm packages."""
    by_pkg: Dict[str, List[str]] = {}
    for p in sorted((RAW / "code_human_js").glob("*.js")):
        pkg = p.name.split("__")[1]
        by_pkg.setdefault(pkg, []).extend(_chunks_from(p.read_text(encoding="utf-8"), _JS_FUNC))
    return _capped(by_pkg, n, seed, cap)


_FNS = ["processData", "calculateTotal", "loadUsers", "parseConfig", "fetchItems", "cleanRecords", "buildReport",
        "sendEmail"]
_TELLS = ["narrate", "steps", "hedge", "attribution", "emoji", "docstring", "except"]
_JAVA_OPS = [("result", "result list", "List<Integer> result = new ArrayList<>();"),
             ("total", "sum of the values", "int total = values.stream().mapToInt(Integer::intValue).sum();"),
             ("count", "number of items", "int count = items.size();"),
             ("data", "data map", "Map<String, Object> data = new HashMap<>();"),
             ("maxValue", "maximum value", "int maxValue = Collections.max(values);"),
             ("name", "user name", 'String name = user.get("name");')]
_JS_OPS = [("result", "result list", "const result = [];"),
           ("total", "sum of the values", "const total = values.reduce((a, b) => a + b, 0);"),
           ("count", "number of items", "const count = items.length;"),
           ("data", "data object", "const data = {};"),
           ("maxValue", "maximum value", "const maxValue = Math.max(...values);"),
           ("name", "user name", "const name = user.name;")]


def _words(ident: str) -> str:
    return re.sub(r"([a-z])([A-Z])", r"\1 \2", ident).lower()


def _ai_body(rng: random.Random, ops: list, tells: List[str], ind: str) -> List[str]:
    lines = []
    if "attribution" in tells:
        lines.append(f"{ind}// Generated by ChatGPT")
    for j, (var, desc, stmt) in enumerate([ops[0]] + rng.sample(ops[1:], 3), start=1):
        if "steps" in tells:
            lines.append(f"{ind}// Step {j}: {desc}")
        elif "narrate" in tells:
            lines.append(f"{ind}// Calculate the {_words(var)}")
        lines.append(f"{ind}{stmt}")
    if "hedge" in tells:
        lines.append(f"{ind}// In a real application, you might need to adjust this logic")
    return lines


def gen_code_ai_java(n: int, seed: int = 43) -> List[dict]:
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        fn = rng.choice(_FNS)
        tells = rng.sample(_TELLS, k=rng.randint(2, 4))
        lines = ["public class ReportService {", ""]
        if "docstring" in tells:
            lines += ["    /**", f"     * This method is used to {_words(fn)}.", "     */"]
        lines.append(f"    public List<Integer> {fn}(List<Integer> values, List<String> items, "
                     "Map<String, String> user) {")
        lines += _ai_body(rng, _JAVA_OPS, tells, " " * 8)
        if "except" in tells:
            catch = rng.choice(["        } catch (Exception e) {", "        } catch (Exception e) {\n"
                                "            e.printStackTrace();"])
            lines += ["        try {", "            result.add(total);", catch, "        }"]
        if "emoji" in tells:
            lines.append('        System.out.println("✅ Done processing!");')
        lines += ["        return result;", "    }", "}"]
        out.append({"text": "\n".join(lines) + "\n", "expected": "rewrite", "tells": tells})
    return out


def gen_code_ai_js(n: int, seed: int = 44) -> List[dict]:
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        fn = rng.choice(_FNS)
        tells = rng.sample(_TELLS, k=rng.randint(2, 4))
        lines = []
        if "docstring" in tells:
            lines += ["/**", f" * This function is used to {_words(fn)}.", " */"]
        lines.append(f"function {fn}(values, items, user) {{")
        lines += _ai_body(rng, _JS_OPS, tells, "  ")
        if "except" in tells:
            lines += rng.choice([["  try {", "    result.push(total);", "  } catch (err) {}"],
                                 ["  try {", "    result.push(total);", "  } catch {", "  }"],
                                 ["  saveResult(result).catch(() => {});"]])
        if "emoji" in tells:
            lines.append(rng.choice(['  console.log("✅ Done processing!");', '  console.info("🚀 Report ready");']))
        lines += ["  return result;", "}", "", f"module.exports = {{ {fn} }};"]
        out.append({"text": "\n".join(lines) + "\n", "expected": "rewrite", "tells": tells})
    return out


# --------------------------------------------------------------------------------------
# 6. Plans (AI-style vs human-style, generated)
# --------------------------------------------------------------------------------------
GENERIC_ACTIONS = ["Conduct thorough research", "Identify key stakeholders", "Define clear objectives",
                   "Gather requirements", "Monitor progress", "Evaluate results", "Establish KPIs",
                   "Align stakeholders", "Leverage best practices", "Foster continuous improvement"]
METRICS = ["improve efficiency", "enhance user experience", "drive growth", "boost engagement",
           "streamline processes", "optimize performance"]
SPECIFIC = ["Migrate the billing DB to Postgres 16", "Cut p95 checkout latency from 800 ms to 300 ms",
            "Ship the Android offline mode behind a flag", "Rewrite the CSV importer to stream rows",
            "Add SSO for the 3 enterprise pilots", "Retire the v1 search API", "Fix the 14 open P1 bugs",
            "Run the pricing A/B test on 10% of EU traffic", "Hire 2 backend engineers", "Move CI to arm64 runners"]
PEOPLE = ["@ana", "@ravi", "@li", "@marta", "@kenji", "@sam"]


def gen_plans(n: int, seed: int = 19) -> List[dict]:
    rng = random.Random(seed)
    out = []
    for i in range(n):
        if i % 2 == 0:
            weeks = rng.randint(1, 4)
            lines = [f"## Project Plan: {rng.choice(['Website Redesign', 'CRM Rollout', 'Mobile App Launch'])}", ""]
            for ph in range(1, rng.randint(3, 5) + 1):
                lines.append(f"### Phase {ph}: {rng.choice(['Discovery', 'Planning', 'Execution', 'Testing', 'Launch'])} ({weeks} weeks)")
                for a in rng.sample(GENERIC_ACTIONS, 2):
                    lines.append(f"- **{a.split()[0]}**: {a} to {rng.choice(METRICS)}" if rng.random() < 0.5 else f"- {a}")
            lines += ["", "**Risks:** scope creep, resource constraints, communication gaps."]
            out.append({"text": "\n".join(lines), "expected": "rewrite"})
        else:
            lines = [f"Plan for {rng.choice(['Q3', 'the March release', 'sprint 42'])}", ""]
            for j, task in enumerate(rng.sample(SPECIFIC, rng.randint(4, 7)), start=1):
                due = f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"
                dep = f" (after {j - 1})" if j > 1 and rng.random() < 0.4 else (" (in parallel)" if rng.random() < 0.3 else "")
                lines.append(f"{j}. {task} - {rng.choice(PEOPLE)}, due {due}{dep}")
            lines += ["", f"Biggest risk: {rng.choice(['the Postgres cutover needs a 2h freeze', 'Ravi is out in week 3', 'vendor SLA unclear'])}."]
            out.append({"text": "\n".join(lines), "expected": "keep"})
    return out
