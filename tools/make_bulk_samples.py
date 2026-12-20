"""Build the local bulk sample set: 1,000 files per category in samples/bulk/ (git-ignored).

    python tools/make_bulk_samples.py            # everything (PDFs and images need Chromium)
    python tools/make_bulk_samples.py --text     # text, code, plans, slides, meaning pairs only
    python tools/make_bulk_samples.py --n 200    # smaller set

Sources, so nobody over-reads the numbers:
  * ai-prose-en, ai-prose-zh: real ChatGPT answers from HC3 (CC BY-SA 4.0), data/raw/hc3.
  * ai-prose-<lang> (other languages, en-US, en-GB): sentences assembled from hand-written templates in the
    style of machine text. They share vocabulary with the rule packs, so detection on them is in-distribution:
    it checks the pipeline end to end, not real-world accuracy. HC3 is the real-world measure.
  * human-prose-<lang>: Wikipedia intros (CC BY-SA) first, topped up with groups of Tatoeba sentences
    (CC BY 2.0 FR) or HC3 human answers. Needs tools/fetch_data.py to have run.
  * code, plans, slides, meaning pairs: seeded generators (tools/gen.py plus the slide templates here).
  * pdf, image: rendered with headless Chromium from the templated prose, with the source text saved next to
    each file so a run can check what came back out.

Every category folder has the files plus manifest.jsonl (one line per file: id, file, lang, expected, ...).
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
import sys
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "samples" / "bulk"
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "skills" / "ai-to-human" / "scripts"))

import gen  # noqa: E402

# --------------------------------------------------------------------------------------
# Templates in the style of machine text. {t} topic, {n} count, {p} percent, {y} year, {m} money.
# --------------------------------------------------------------------------------------
BANK: Dict[str, Dict[str, List[str]]] = {
    "en": {
        "topics": ["remote work", "customer support", "data privacy", "cloud migration", "employee onboarding",
                   "supply chain planning", "online learning", "mobile banking", "renewable energy", "team culture"],
        "openers": ["In today's fast-paced world, {t} has become more important than ever.",
                    "In the ever-evolving landscape of business, {t} plays a pivotal role.",
                    "Let's delve into why {t} matters for every {organization}.",
                    "In an increasingly digital world, {t} is no longer optional.",
                    "When it comes to {t}, there is a myriad of factors to consider."],
        "bodies": ["It's important to note that {t} can empower teams to achieve more.",
                   "Furthermore, a robust approach to {t} fosters a culture of trust and accountability.",
                   "By leveraging cutting-edge tools, every {organization} can seamlessly {optimize} its processes.",
                   "Moreover, {t} enables leaders to {prioritize} what truly matters.",
                   "Not only does {t} drive efficiency, but it also enhances the overall experience.",
                   "This shift in {behavior} is a testament to how quickly expectations are changing.",
                   "Additionally, it serves as a cornerstone for long-term growth and innovation.",
                   "At the {center} of this transformation lies a commitment to continuous improvement."],
        "facts": ["Our team of {n} people adopted this in {y}, and costs fell by {p}%.",
                  "In {y}, we spent {m} on the rollout and reached {n} users.",
                  "Response times dropped by {p}% across {n} sites in {y}.",
                  "The pilot did not include the {n} branch offices, and the budget was {m}."],
        "closers": ["In conclusion, {t} is not just a trend; it's a fundamental shift.",
                    "Ultimately, embracing {t} will unlock new opportunities for growth.",
                    "In summary, {t} is a key driver of success in today's dynamic environment.",
                    "By embracing {t}, organizations can thrive in an ever-changing world.",
                    "Overall, the future of {t} looks incredibly promising."],
        "slide_titles": ["Unlocking the Power of {T}", "Empowering Growth Through {T}", "{T}: A Holistic Approach",
                         "Driving Innovation in {T}", "The Future of {T}"],
        "slide_bullets": ["Leverage cutting-edge solutions to seamlessly transform workflows.",
                          "Foster a culture of collaboration and excellence.",
                          "Unlock unparalleled value in today's dynamic landscape.",
                          "Drive meaningful engagement across the board.",
                          "Harness synergies to maximize impact."],
        "plain_title": ["What changed in {t}", "{T}: where we are", "Notes on {t}"],
        "plain_bullets": ["We tried it with two teams first.", "Most of the work was cleaning old data.",
                          "People used it once the setup was simpler.", "The slow part was approvals, not tools."],
        "money": ["$12,500", "$48,000", "$7,250", "$120,000", "$3,900"],
    },
    "hi": {
        "topics": ["शिक्षा क्षेत्र", "डिजिटल भुगतान", "ग्राहक सेवा विभाग", "स्वास्थ्य क्षेत्र", "कृषि क्षेत्र",  # all masculine
                   "साइबर सुरक्षा तंत्र", "ऊर्जा क्षेत्र", "दूरस्थ कार्य", "कौशल विकास", "शहरी परिवहन"],
        "openers": ["आज के डिजिटल युग में {t} एक महत्वपूर्ण भूमिका निभाता है।",
                    "तेजी से बदलती दुनिया में {t} का महत्व लगातार बढ़ रहा है।",
                    "यह ध्यान रखना महत्वपूर्ण है कि {t} हमारे जीवन का अभिन्न अंग बन चुका है।",
                    "वर्तमान समय में {t} पहले से कहीं अधिक आवश्यक हो गया है।",
                    "आधुनिक युग में {t} ने एक नई क्रांति ला दी है।"],
        "bodies": ["इसके अलावा, {t} लोगों को सशक्त बनाने में मदद करता है।",
                   "न केवल यह समय की बचत करता है, बल्कि यह गुणवत्ता में भी सुधार करता है।",
                   "इसके साथ ही, {t} पारदर्शिता और जवाबदेही को बढ़ावा देता है।",
                   "यह कहना गलत नहीं होगा कि {t} विकास की आधारशिला है।",
                   "अत्याधुनिक तकनीक के माध्यम से {t} को और प्रभावी बनाया जा सकता है।",
                   "इसके परिणामस्वरूप, संगठनों की कार्यक्षमता में उल्लेखनीय वृद्धि होती है।",
                   "यह एक समग्र दृष्टिकोण को अपनाने की आवश्यकता को दर्शाता है।",
                   "निस्संदेह, {t} भविष्य की दिशा तय करेगा।"],
        "facts": ["हमारे जिले में {y} में {n} लोगों ने इसे अपनाया और खर्च {p}% कम हुआ।",
                  "{y} में इस परियोजना पर {m} खर्च हुए और {n} परिवारों को लाभ मिला।",
                  "{n} गांवों में अभी यह सुविधा उपलब्ध नहीं है।",
                  "{y} में शिकायतें {p}% कम हुईं, पर बजट {m} ही रहा।"],
        "closers": ["निष्कर्ष के रूप में, {t} भविष्य की कुंजी है।",
                    "अंततः, {t} को पूरी तरह से अपनाना समय की मांग है।",
                    "संक्षेप में, {t} सफलता का एक महत्वपूर्ण स्तंभ है।",
                    "समग्र रूप से, {t} का भविष्य अत्यंत उज्ज्वल दिखाई देता है।"],
        "slide_titles": ["{T} की शक्ति", "{T}: सफलता की कुंजी", "{T} के माध्यम से सशक्तिकरण"],
        "slide_bullets": ["आज के डिजिटल युग में यह महत्वपूर्ण भूमिका निभाता है।",
                          "यह ध्यान रखना महत्वपूर्ण है कि हर व्यक्ति को अवसर मिले।",
                          "अत्याधुनिक समाधानों से कार्यक्षमता को नई ऊंचाइयों तक ले जाएं।"],
        "plain_title": ["{T}: अब तक क्या हुआ", "{T} पर कुछ बातें"],
        "plain_bullets": ["पहले दो टीमों के साथ आजमाया।", "सबसे ज़्यादा समय पुराना डेटा ठीक करने में लगा।",
                          "सेटअप आसान होते ही लोग इसे इस्तेमाल करने लगे।"],
        "money": ["₹12,500", "₹48,000", "₹2,50,000", "₹7,500", "₹1,20,000"],
    },
    "mr": {
        "topics": ["ऑनलाइन शिक्षण", "डिजिटल पेमेंट", "ग्राहक सेवा क्षेत्र", "आरोग्य क्षेत्र", "शेती तंत्रज्ञान",  # all neuter
                   "सायबर सुरक्षा तंत्रज्ञान", "ऊर्जा क्षेत्र", "घरून काम", "कौशल्य प्रशिक्षण", "शहरी वाहतूक नियोजन"],
        "openers": ["आजच्या डिजिटल युगात {t} महत्त्वाची भूमिका बजावते.",
                    "झपाट्याने बदलणाऱ्या जगात {t} अधिकाधिक महत्त्वाचे ठरत आहे.",
                    "हे लक्षात घेणे महत्त्वाचे आहे की {t} आपल्या जीवनाचा अविभाज्य भाग बनले आहे.",
                    "सध्याच्या काळात {t} पूर्वीपेक्षा अधिक आवश्यक झाले आहे."],
        "bodies": ["याशिवाय, {t} लोकांना सक्षम बनवण्यास मदत करते.",
                   "केवळ वेळच वाचत नाही, तर गुणवत्ताही सुधारते.",
                   "त्याचबरोबर, {t} पारदर्शकता आणि जबाबदारी वाढवते.",
                   "असे म्हणणे चुकीचे ठरणार नाही की {t} म्हणजे विकासाचा पाया आहे.",
                   "अत्याधुनिक तंत्रज्ञानाच्या माध्यमातून {t} अधिक प्रभावी बनवता येते.",
                   "परिणामी, संस्थांच्या कार्यक्षमतेत लक्षणीय वाढ होते.",
                   "निःसंशयपणे, {t} भविष्याची दिशा ठरवेल."],
        "facts": ["आमच्या तालुक्यात {y} मध्ये {n} लोकांनी हे स्वीकारले आणि खर्च {p}% कमी झाला.",
                  "{y} मध्ये या प्रकल्पावर {m} खर्च झाले आणि {n} कुटुंबांना फायदा झाला.",
                  "{n} गावांमध्ये अजून ही सुविधा उपलब्ध नाही.",
                  "{y} मध्ये तक्रारी {p}% कमी झाल्या, पण बजेट {m} इतकेच राहिले."],
        "closers": ["शेवटी, असे म्हणता येईल की {t} ही उज्ज्वल भविष्याची गुरुकिल्ली आहे.",
                    "थोडक्यात, {t} म्हणजे यशाचा महत्त्वाचा आधारस्तंभ आहे.",
                    "एकंदरीत, {t} पुढील काळात आणखी महत्त्वाचे ठरेल."],
        "slide_titles": ["{T}: नवी दिशा", "{T}: यशाची गुरुकिल्ली"],
        "slide_bullets": ["आजच्या डिजिटल युगात हे महत्त्वाची भूमिका बजावते.",
                          "हे लक्षात घेणे महत्त्वाचे आहे की प्रत्येकाला संधी मिळावी.",
                          "अत्याधुनिक उपायांनी कार्यक्षमता नव्या उंचीवर न्या."],
        "plain_title": ["{T}: आतापर्यंत काय झाले", "{T}: थोडक्यात"],
        "plain_bullets": ["आधी दोन टीमसोबत करून पाहिले.", "सगळ्यात जास्त वेळ जुना डेटा दुरुस्त करण्यात गेला.",
                          "सेटअप सोपा झाल्यावर लोक वापरू लागले."],
        "money": ["₹12,500", "₹48,000", "₹2,50,000", "₹7,500", "₹1,20,000"],
    },
    "es": {
        "topics": ["el trabajo remoto", "la atención al cliente", "la privacidad de datos", "la migración a la nube",
                   "la formación online", "la banca móvil", "la energía renovable", "la logística",
                   "la cultura de equipo", "la ciberseguridad"],
        "openers": ["En el mundo actual, {t} juega un papel fundamental.",
                    "En un entorno en constante evolución, {t} se ha vuelto más importante que nunca.",
                    "Cabe destacar que {t} está transformando la manera en que trabajamos.",
                    "Hoy en día, {t} ya no es una opción, sino una necesidad."],
        "bodies": ["Además, {t} permite optimizar procesos de manera eficiente.",
                   "No solo reduce costes, sino que también mejora la experiencia del cliente.",
                   "Asimismo, {t} fomenta una cultura de confianza y colaboración.",
                   "Es importante destacar que {t} potencia la productividad de los equipos.",
                   "Gracias a herramientas de vanguardia, las empresas pueden impulsar su crecimiento.",
                   "Por otro lado, {t} se ha convertido en un pilar clave de la innovación.",
                   "De esta manera, las organizaciones pueden afrontar los desafíos del futuro."],
        "facts": ["Nuestro equipo de {n} personas lo adoptó en {y} y los costes bajaron un {p} %.",
                  "En {y} invertimos {m} y llegamos a {n} usuarios.",
                  "Las {n} oficinas regionales todavía no usan el nuevo sistema.",
                  "En {y} el tiempo de respuesta bajó un {p} %, con un presupuesto de {m}."],
        "closers": ["En conclusión, {t} no es solo una tendencia, sino una oportunidad única.",
                    "En definitiva, apostar por {t} es clave para el éxito.",
                    "En resumen, {t} será un motor esencial del crecimiento."],
        "slide_titles": ["{T}: una visión integral", "{T} en el centro de todo", "{T}: lo que viene"],
        "slide_bullets": ["En el mundo actual, la innovación juega un papel fundamental.",
                          "Cabe destacar que la colaboración potencia los resultados.",
                          "Optimizar procesos de manera eficiente y sostenible."],
        "plain_title": ["Qué cambió en {t}", "{T}: dónde estamos"],
        "plain_bullets": ["Lo probamos primero con dos equipos.", "Lo más lento fue limpiar datos viejos.",
                          "La gente lo usó cuando la configuración fue más simple."],
        "money": ["12.500 €", "48.000 €", "7.250 €", "120.000 €"],
    },
    "fr": {
        "topics": ["le télétravail", "le service client", "la protection des données", "la migration vers le cloud",
                   "la formation en ligne", "la banque mobile", "l'énergie renouvelable", "la logistique",
                   "la cybersécurité", "la culture d'équipe"],
        "openers": ["Dans le monde d'aujourd'hui, {t} joue un rôle crucial.",
                    "Dans un contexte en constante évolution, {t} occupe une place essentielle.",
                    "Il est important de noter que {t} transforme notre façon de travailler.",
                    "À l'ère du numérique, {t} n'est plus une option."],
        "bodies": ["De plus, {t} permet d'optimiser les processus de manière efficace.",
                   "Non seulement cela réduit les coûts, mais cela améliore également l'expérience client.",
                   "Par ailleurs, il convient de souligner que {t} favorise une culture de confiance.",
                   "En outre, {t} constitue un levier essentiel de la performance.",
                   "Grâce à des outils de pointe, les entreprises peuvent accélérer leur croissance.",
                   "Ainsi, les organisations sont mieux armées pour relever les défis de demain."],
        "facts": ["Notre équipe de {n} personnes l'a adopté en {y} et les coûts ont baissé de {p} %.",
                  "En {y}, nous avons investi {m} et atteint {n} utilisateurs.",
                  "Les {n} agences régionales n'utilisent pas encore le nouvel outil.",
                  "En {y}, le délai de réponse a baissé de {p} %, avec un budget de {m}."],
        "closers": ["En conclusion, {t} n'est pas seulement une tendance : c'est un enjeu stratégique majeur.",
                    "En définitive, miser sur {t} est la clé du succès.",
                    "En somme, {t} sera un moteur essentiel de la croissance."],
        "slide_titles": ["{T} : une approche globale", "{T} au cœur de la stratégie"],
        "slide_bullets": ["Dans le monde d'aujourd'hui, l'innovation joue un rôle crucial.",
                          "Il est important de noter que la collaboration renforce les résultats.",
                          "Optimiser les processus de manière efficace et durable."],
        "plain_title": ["Ce qui a changé : {t}", "{T} : où en est-on"],
        "plain_bullets": ["On l'a d'abord testé avec deux équipes.", "Le plus long : nettoyer les vieilles données.",
                          "Les gens l'ont adopté quand la configuration est devenue simple."],
        "money": ["12 500 €", "48 000 €", "7 250 €", "120 000 €"],
    },
    "pt": {
        "topics": ["o trabalho remoto", "o atendimento ao cliente", "a privacidade de dados", "a migração para a nuvem",
                   "o ensino a distância", "o banco digital", "a energia renovável", "a logística",
                   "a cibersegurança", "a cultura de equipe"],
        "openers": ["No mundo atual, {t} desempenha um papel fundamental.",
                    "Em um cenário em constante evolução, {t} tornou-se mais importante do que nunca.",
                    "Vale ressaltar que {t} está transformando a forma como trabalhamos.",
                    "Nos dias de hoje, {t} deixou de ser uma opção."],
        "bodies": ["Além disso, {t} permite otimizar processos de forma eficiente.",
                   "Não apenas reduz custos, mas também melhora a experiência do cliente.",
                   "Ademais, {t} promove uma cultura de confiança e colaboração.",
                   "É importante destacar que {t} alavanca a produtividade das equipes.",
                   "Com ferramentas de ponta, as empresas podem impulsionar seu crescimento.",
                   "Dessa forma, as organizações ficam preparadas para os desafios do futuro."],
        "facts": ["Nossa equipe de {n} pessoas adotou isso em {y} e os custos caíram {p}%.",
                  "Em {y}, investimos {m} e alcançamos {n} usuários.",
                  "As {n} filiais regionais ainda não usam o novo sistema.",
                  "Em {y}, o tempo de resposta caiu {p}%, com orçamento de {m}."],
        "closers": ["Em suma, {t} não é apenas uma tendência, mas sim um compromisso com o futuro.",
                    "Em conclusão, {t} é essencial para o sucesso.",
                    "Por fim, {t} será um motor essencial do crescimento."],
        "slide_titles": ["{T}: uma visão integrada", "{T} em foco"],
        "slide_bullets": ["No mundo atual, a inovação desempenha um papel fundamental.",
                          "Vale ressaltar que a colaboração potencializa os resultados.",
                          "Otimizar processos de forma eficiente e sustentável."],
        "plain_title": ["{T}: o que mudou", "{T}: onde estamos"],
        "plain_bullets": ["Testamos primeiro com duas equipes.", "O mais demorado foi limpar dados antigos.",
                          "As pessoas usaram quando a configuração ficou simples."],
        "money": ["R$ 12.500", "R$ 48.000", "R$ 7.250", "R$ 120.000"],
    },
    "zh": {
        "topics": ["远程办公", "客户服务", "数据隐私", "云迁移", "在线教育", "移动支付", "新能源", "供应链管理",
                   "团队文化", "网络安全"],
        "openers": ["随着科技的不断发展，{t}发挥着越来越重要的作用。", "在当今快速变化的时代，{t}的重要性日益凸显。",
                    "值得注意的是，{t}正在深刻地改变着我们的工作方式。", "在数字化浪潮下，{t}已成为不可或缺的一部分。"],
        "bodies": ["首先，{t}能够有效提升工作效率。", "其次，它可以显著降低运营成本。",
                   "此外，{t}还能为用户提供更加个性化的服务。", "不仅如此，{t}还能促进团队之间的协作。",
                   "通过赋能员工，{t}为企业高质量发展注入新动能。", "与此同时，{t}也面临着诸多挑战。",
                   "因此，我们需要深入探讨{t}的发展路径。"],
        "facts": ["我们团队{n}人在{y}年开始采用，成本下降了{p}%。", "{y}年我们投入了{m}，覆盖{n}名用户。",
                  "目前还有{n}个分部没有使用新系统。", "{y}年响应时间缩短了{p}%，预算为{m}。"],
        "closers": ["总而言之，{t}不仅是一种趋势，更是推动行业发展的重要引擎。", "综上所述，{t}的未来充满无限可能。",
                    "总之，{t}将在未来发挥更加重要的作用。"],
        "slide_titles": ["赋能{T}", "{T}：成功的关键"],
        "slide_bullets": ["随着科技的不断发展，沟通发挥着重要作用。", "值得注意的是，团队需要深入探讨工作方式。",
                          "全面提升效率，打造高质量发展新格局。"],
        "plain_title": ["{T}：做了什么", "{T}的进展"],
        "plain_bullets": ["先在两个团队试了一下。", "最费时间的是清理旧数据。", "设置简单以后，大家就开始用了。"],
        "money": ["12,500元", "48,000元", "7,250元", "120万元"],
    },
    "ja": {
        "topics": ["リモートワーク", "カスタマーサポート", "データ保護", "クラウド移行", "オンライン学習", "モバイル決済",
                   "再生可能エネルギー", "物流管理", "チーム文化", "サイバーセキュリティ"],
        "openers": ["現代社会において、{t}は重要な役割を果たしています。", "急速に変化する時代において、{t}の重要性はますます高まっています。",
                    "言うまでもなく、{t}は私たちの働き方を大きく変えつつあります。", "デジタル化が進む中で、{t}は欠かせない存在となっています。"],
        "bodies": ["また、{t}によって業務効率の向上が期待できます。", "さらに、コスト削減にもつながると考えられます。",
                   "加えて、{t}は従業員の働き方にも大きな影響を与えます。", "このように、{t}は企業の競争力を高める鍵となります。",
                   "最先端のツールを活用することで、よりシームレスな体験が実現できます。", "一方で、{t}にはいくつかの課題も存在します。"],
        "facts": ["当社では{y}年に{n}人のチームで導入し、コストを{p}%削減しました。", "{y}年に{m}を投資し、{n}人の利用者に届きました。",
                  "{n}か所の支店では、まだ新しいシステムを使っていません。", "{y}年には対応時間が{p}%短縮され、予算は{m}でした。"],
        "closers": ["まとめると、{t}は企業の持続的な成長に不可欠であると言えるでしょう。", "結論として、{t}の未来は非常に明るいと言えます。",
                    "今後も{t}の重要性はますます高まっていくでしょう。"],
        "slide_titles": ["{T}の可能性", "{T}：成功への鍵"],
        "slide_bullets": ["現代社会において、コミュニケーションは重要な役割を果たしています。", "まとめると、チームワークは成功に不可欠です。",
                          "最先端の技術で業務をシームレスに変革します。"],
        "plain_title": ["{T}：やったこと", "{T}の進み具合"],
        "plain_bullets": ["まず2つのチームで試しました。", "一番時間がかかったのは古いデータの整理です。", "設定が簡単になってから使われ始めました。"],
        "money": ["12,500円", "48,000円", "7,250円", "120万円"],
    },
}
VARIANTS = {"en-US": {"organization": "organization", "optimize": "optimize", "prioritize": "prioritize",
                      "behavior": "behavior", "center": "center"},
            "en-GB": {"organization": "organisation", "optimize": "optimise", "prioritize": "prioritise",
                      "behavior": "behaviour", "center": "centre"}}
SEP = {"zh": "", "ja": ""}


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def _fill(tpl: str, slots: Dict[str, str]) -> str:
    for k, v in slots.items():
        tpl = tpl.replace("{" + k + "}", v)
    return tpl


def ai_doc(lang: str, rng: random.Random, variant: str = "en-US") -> Dict[str, str]:
    base = lang.split("-")[0]
    b = BANK[base]
    t = rng.choice(b["topics"])
    slots = {"t": t, "T": _cap(t), "n": str(rng.randint(6, 950)), "p": str(rng.randint(5, 70)),
             "y": str(rng.randint(2019, 2026)), "m": rng.choice(b["money"])}
    if base == "en":
        slots.update(VARIANTS[variant])
    if base == "en":  # always include one US/UK spelling so en-US and en-GB differ
        spelled = [x for x in b["bodies"] if any("{" + k + "}" in x for k in VARIANTS["en-US"])]
        first = rng.choice(spelled)
        bodies = [first] + rng.sample([x for x in b["bodies"] if x != first], 2)
        rng.shuffle(bodies)
    else:
        bodies = rng.sample(b["bodies"], 3)
    sents = [rng.choice(b["openers"])] + bodies[:2] + [rng.choice(b["facts"])] + bodies[2:] + \
        [rng.choice(b["closers"])]
    sents = [_cap(_fill(s, slots)) if base not in SEP else _fill(s, slots) for s in sents]
    sep = SEP.get(base, " ")
    paras = [sep.join(sents[:2]), sep.join(sents[2:5]), sents[5]]
    return {"text": "\n\n".join(paras) + "\n", "topic": t, "title": _cap(t)}


def slide_ai(lang: str, rng: random.Random) -> Dict[str, object]:
    b = BANK[lang]
    t = rng.choice(b["topics"])
    slots = {"t": t, "T": _cap(t), "n": str(rng.randint(6, 95)), "p": str(rng.randint(5, 70)),
             "y": str(rng.randint(2019, 2026)), "m": rng.choice(b["money"])}
    title = _fill(rng.choice(b["slide_titles"]), slots)
    bullets = [_fill(x, slots) for x in rng.sample(b["slide_bullets"], 2)]
    fact = {"en": "Budget: {m}", "hi": "बजट: {m}", "mr": "बजेट: {m}", "es": "Presupuesto: {m}",
            "fr": "Budget : {m}", "pt": "Orçamento: {m}", "zh": "预算：{m}", "ja": "予算：{m}"}[lang]
    fact = _fill(fact, slots)
    plain = [_fill(rng.choice(b["plain_title"]), slots)] + rng.sample(b["plain_bullets"], 2) + [fact]
    return {"lines": [title] + bullets + [fact], "rewrite": plain, "topic": t}


# --------------------------------------------------------------------------------------
# Slides as Markdown outlines (English): AI-style vs specific, human-style
# --------------------------------------------------------------------------------------
HUMAN_SLIDES = [("Churn fell to {a}% after the {mon} pricing change", ["Mostly annual plans; monthly churn flat",
                 "{n} accounts moved to the new tier", "Next: test the same change in the EU"]),
                ("Support backlog is down from {n} to {k} tickets", ["Two people moved from billing to support",
                 "Median first reply: {a} h", "Still slow on weekends"]),
                ("We will miss the {mon} launch by two weeks", ["SSO vendor contract signed late",
                 "Everything else is on track", "Ask: approve one contractor for {k} weeks"]),
                ("Page load is {a}x faster on mobile", ["Dropped the old analytics script",
                 "Images now served at the right size", "{n} pages still use the legacy template"])]
MONTHS = ["January", "March", "May", "July", "September", "November"]


def slides_md(rng: random.Random, ai: bool) -> str:
    out = [f"# {rng.choice(['Q3 Review', 'Team Update', 'Product Strategy', 'All-Hands'])}", ""]
    human_picks = rng.sample(HUMAN_SLIDES, len(HUMAN_SLIDES))
    for i in range(1, rng.randint(3, 4) + 1):
        if ai:
            b = BANK["en"]
            t = rng.choice(b["topics"])
            out.append(f"## Slide {i}: {_fill(rng.choice(b['slide_titles']), {'T': t.title(), 't': t})}")
            out += ["- " + x for x in rng.sample(b["slide_bullets"], 3)]
        else:
            title, bullets = human_picks[i - 1]
            slots = {"a": str(rng.randint(2, 9)), "n": str(rng.randint(40, 400)), "k": str(rng.randint(3, 30)),
                     "mon": rng.choice(MONTHS)}
            out.append(f"## {_fill(title, slots)}")
            out += ["- " + _fill(x, slots) for x in bullets]
        out.append("")
    return "\n".join(out)


# --------------------------------------------------------------------------------------
# Writing helpers
# --------------------------------------------------------------------------------------
def write_category(name: str, items: List[dict], ext: str) -> None:
    d = OUT / name
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    with (d / "manifest.jsonl").open("w", encoding="utf-8") as mf:
        for i, it in enumerate(items, start=1):
            fname = f"{i:04d}{ext}"
            text = it.pop("text")
            (d / fname).write_text(text, encoding="utf-8")
            mf.write(json.dumps({"id": i, "file": fname, **it}, ensure_ascii=False) + "\n")
    print(f"{name:28s} {len(items)}")


def human_prose(lang: str, n: int, rng: random.Random) -> List[dict]:
    wiki = [t for t in gen.wikipedia(lang) if len(t) > 120]
    out = [{"text": t + "\n", "lang": lang, "expected": "keep", "source": "wikipedia"} for t in wiki[:n]]
    if len(out) < n and lang in ("en", "zh"):
        hum = gen.hc3(lang)["human"]
        rng.shuffle(hum)
        out += [{"text": t + "\n", "lang": lang, "expected": "keep", "source": "hc3-human"} for t in hum[:n - len(out)]]
    if len(out) < n:
        tat = gen.tatoeba(lang)
        rng.shuffle(tat)
        sep = SEP.get(lang, " ")
        k = 0
        while len(out) < n and k + 6 <= len(tat):
            grp = tat[k:k + rng.randint(4, 6)]
            k += len(grp)
            out.append({"text": sep.join(grp) + "\n", "lang": lang, "expected": "keep", "source": "tatoeba"})
    return out[:n]


def build_text(n: int) -> None:
    rng = random.Random(2026_12_08)
    # Real ChatGPT text (HC3)
    for lang in ("en", "zh"):
        ai = gen.hc3(lang)["ai"]
        random.Random(7).shuffle(ai)
        write_category(f"ai-prose-{lang}-hc3", [{"text": t + "\n", "lang": lang, "expected": "rewrite",
                                                 "source": "hc3-chatgpt"} for t in ai[:n]], ".txt")
    build_coling(n)
    # Templated machine-style prose
    for lang in ("en-US", "en-GB", "hi", "mr", "es", "fr", "pt", "zh", "ja"):
        items = []
        for _ in range(n):
            doc = ai_doc(lang, rng, variant=lang if lang.startswith("en") else "en-US")
            items.append({"text": doc["text"], "lang": lang, "expected": "rewrite", "source": "template",
                          "topic": doc["topic"]})
        write_category(f"ai-prose-{lang}", items, ".txt")
    for lang in gen.LANGS:
        write_category(f"human-prose-{lang}", human_prose(lang, n, rng), ".txt")
    # Code
    write_category("code-ai", [{"text": c["text"], "lang": "und", "expected": "rewrite", "tells": c["tells"],
                                "source": "generated"} for c in gen.gen_code_ai(n, seed=31)], ".py")
    write_category("code-human", [{"text": c, "lang": "und", "expected": "keep", "source": "python-stdlib"}
                                  for c in gen.stdlib_chunks(n, seed=32)], ".py")
    build_code_other(n)
    # Plans
    plans = gen.gen_plans(2 * n, seed=33)
    write_category("plan-ai", [{"text": p["text"], "lang": "en", "expected": "rewrite", "source": "generated"}
                               for p in plans if p["expected"] == "rewrite"][:n], ".md")
    write_category("plan-human", [{"text": p["text"], "lang": "en", "expected": "keep", "source": "generated"}
                                  for p in plans if p["expected"] == "keep"][:n], ".md")
    # Slides
    write_category("slides-ai", [{"text": slides_md(rng, True), "lang": "en", "expected": "rewrite",
                                  "source": "template"} for _ in range(n)], ".md")
    write_category("slides-human", [{"text": slides_md(rng, False), "lang": "en", "expected": "keep",
                                     "source": "template"} for _ in range(n)], ".md")
    # Meaning pairs
    cases = gen.gen_meaning(6 * n, seed=34)
    for label, exp in (("meaning-faithful", "PASS"), ("meaning-broken", "FAIL")):
        picked = [c for c in cases if c["expected"] == exp][:n]
        items = []
        for c in picked:
            body = json.dumps({"original": c["original"], "rewrite": c["rewrite"]}, ensure_ascii=False, indent=1)
            meta = {k: v for k, v in c.items() if k not in ("original", "rewrite")}
            items.append({"text": body + "\n", **meta})
        write_category(label, items, ".json")


# COLING 2025 slice -> bulk category. Model names are kept so the report can show a rate per model.
COLING_CATS = {
    "en-gpt4o": ("ai-prose-en-coling-gpt4o", "rewrite"),
    "en-llama3-70b": ("ai-prose-en-coling-llama3", "rewrite"),
    "en-gemma2-9b": ("ai-prose-en-coling-gemma2", "rewrite"),
    "zh-ai": ("ai-prose-zh-coling-gpt3", "rewrite"),
    "en-human": ("human-prose-en-coling", "keep"),
    "zh-human": ("human-prose-zh-coling", "keep"),
}


def build_coling(n: int) -> None:
    for slice_name, (cat, expected) in COLING_CATS.items():
        rows = gen.coling(slice_name)
        if not rows:
            print(f"{cat:28s} skipped (run tools/fetch_data.py coling)")
            continue
        random.Random(f"bulk-{slice_name}").shuffle(rows)
        write_category(cat, [{"text": r["text"] + "\n", "lang": r["lang"], "expected": expected,
                              "source": f"coling2025-{r['source']}-{r['sub_source']}", "model": r["model"]}
                             for r in rows[:n]], ".txt")


def build_code_other(n: int) -> None:
    """Java and JavaScript: AI-style generated code against human library code (JDK, hand-written npm)."""
    write_category("code-ai-java", [{"text": c["text"], "lang": "und", "expected": "rewrite", "tells": c["tells"],
                                     "source": "generated"} for c in gen.gen_code_ai_java(n)], ".java")
    write_category("code-human-java", [{"text": c, "lang": "und", "expected": "keep", "source": "jdk-src"}
                                       for c in gen.java_chunks(n)], ".java")
    write_category("code-ai-js", [{"text": c["text"], "lang": "und", "expected": "rewrite", "tells": c["tells"],
                                   "source": "generated"} for c in gen.gen_code_ai_js(n)], ".js")
    write_category("code-human-js", [{"text": c, "lang": "und", "expected": "keep", "source": "npm-local"}
                                     for c in gen.js_chunks(n)], ".js")


def build_pdfs(n: int) -> None:
    from aitoh.adapters import pdf
    from playwright.sync_api import sync_playwright

    rng = random.Random(41)
    langs = ["en", "hi", "mr", "es", "fr", "pt", "zh", "ja"]
    d = OUT / "pdf"
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    with sync_playwright() as p, (d / "manifest.jsonl").open("w", encoding="utf-8") as mf:
        browser = p.chromium.launch()
        page = browser.new_page()
        for i in range(1, n + 1):
            lang = langs[(i - 1) % len(langs)]
            doc = ai_doc(lang, rng, variant="en-US")
            md = f"# {doc['title']}\n\n{doc['text']}"
            if i % 4 == 0:  # every fourth PDF carries a table
                md += "\n| Item | Value |\n|---|---|\n| A | " + str(rng.randint(10, 999)) + " |\n| B | " + \
                      str(rng.randint(10, 999)) + " |\n"
            page.set_content(pdf.html_document(md, lang, doc["title"]), wait_until="load")
            page.evaluate("document.fonts.ready.then(() => true)")
            page.pdf(path=str(d / f"{i:04d}.pdf"), format="A4", print_background=True, prefer_css_page_size=True)
            (d / f"{i:04d}.source.md").write_text(md, encoding="utf-8")
            mf.write(json.dumps({"id": i, "file": f"{i:04d}.pdf", "source": f"{i:04d}.source.md", "lang": lang,
                                 "expected": "rewrite", "table": i % 4 == 0}, ensure_ascii=False) + "\n")
            if i % 100 == 0:
                print(f"pdf {i}/{n}", flush=True)
        browser.close()
    print(f"{'pdf':28s} {n}")


def build_images(n: int) -> None:
    from playwright.sync_api import sync_playwright

    rng = random.Random(42)
    langs = ["en", "hi", "mr", "es", "fr", "pt", "zh", "ja"]
    bgs = [("#f7f4ee", "#1d2a3a"), ("#eef3f8", "#14213d"), ("#ffffff", "#222222"), ("#1f2937", "#f9fafb")]
    d = OUT / "image"
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    with sync_playwright() as p, (d / "manifest.jsonl").open("w", encoding="utf-8") as mf:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1000, "height": 560})
        for i in range(1, n + 1):
            lang = langs[(i - 1) % len(langs)]
            s = slide_ai(lang, rng)
            bg, fg = bgs[i % len(bgs)]
            lis = "".join(f"<li>{t}</li>" for t in s["lines"][1:])
            page.set_content(f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><style>
            body{{margin:0;width:1000px;height:560px;background:{bg};font-family:'Segoe UI','Nirmala UI',
            'Microsoft YaHei','Yu Gothic',sans-serif;color:{fg}}} h1{{margin:0;padding:60px 70px 20px;font-size:44px}}
            ul{{margin:0 70px;padding-left:28px;font-size:25px;line-height:1.5}} li{{margin:0 0 22px}}
            </style></head><body><h1>{s['lines'][0]}</h1><ul>{lis}</ul></body></html>""")
            page.evaluate("document.fonts.ready.then(() => true)")
            page.screenshot(path=str(d / f"{i:04d}.png"))
            mf.write(json.dumps({"id": i, "file": f"{i:04d}.png", "lang": lang, "expected": "rewrite",
                                 "lines": s["lines"], "rewrite": s["rewrite"], "background": bg},
                                ensure_ascii=False) + "\n")
            if i % 100 == 0:
                print(f"image {i}/{n}", flush=True)
        browser.close()
    print(f"{'image':28s} {n}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--text", action="store_true", help="skip PDFs and images")
    ap.add_argument("--code-only", action="store_true", help="only the Java and JavaScript code sets")
    ap.add_argument("--coling-only", action="store_true", help="only the COLING 2025 real-model sets")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.coling_only:
        build_coling(args.n)
        return 0
    if args.code_only:
        build_code_other(args.n)
        return 0
    build_text(args.n)
    if not args.text:
        build_pdfs(args.n)
        build_images(args.n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
