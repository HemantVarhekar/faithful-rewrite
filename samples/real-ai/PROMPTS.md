# Real AI text: prompt pack

The scores in `reports/bulk-samples.md` mostly come from template text. This pack measures the skill on what today's AI tools actually write.

1. Open a fresh chat in the tool you want to test (ChatGPT, Gemini, Copilot...). No custom instructions, no memory, default settings.
2. Paste each prompt below unchanged, one per chat or one after another, and copy the answer.
3. Save it as `data/real-ai/<tool>/<lang>/<nn>.txt` (for example `data/real-ai/chatgpt/hi/07.txt`). Or paste all answers of one language into `data/real-ai/<tool>/<lang>/answers.txt`, each after a line like `=== 07 ===`.
4. Run `python tools/score_real_ai.py`. The result goes to `reports/real-ai.md`.

`data/` is gitignored, so the answers stay on this machine.

## English (`en`)

01. Write a short blog post (about 200 words) about remote work.
02. Write an email to my team announcing changes related to remote work.
03. Write a LinkedIn post about remote work.
04. Explain remote work to a beginner in two paragraphs.
05. Write the introduction for a report on remote work.
06. Write a product description for an app that helps with remote work.
07. Write a short speech for a team meeting about remote work.
08. Write one paragraph for a school essay on remote work.
09. Summarise the pros and cons of remote work.
10. Write a newsletter section about remote work.
11. Write a short blog post (about 200 words) about saving money as a student.
12. Write an email to my team announcing changes related to saving money as a student.
13. Write a LinkedIn post about saving money as a student.
14. Explain saving money as a student to a beginner in two paragraphs.
15. Write the introduction for a report on saving money as a student.
16. Write a product description for an app that helps with saving money as a student.
17. Write a short speech for a team meeting about saving money as a student.
18. Write one paragraph for a school essay on saving money as a student.
19. Summarise the pros and cons of saving money as a student.
20. Write a newsletter section about saving money as a student.

## Spanish (`es`)

01. Escribe una entrada de blog breve (unas 200 palabras) sobre el trabajo remoto.
02. Escribe un correo a mi equipo para anunciar novedades sobre el trabajo remoto.
03. Escribe una publicación de LinkedIn sobre el trabajo remoto.
04. Explica el trabajo remoto a un principiante en dos párrafos.
05. Escribe la introducción de un informe sobre el trabajo remoto.
06. Escribe la descripción de una app pensada para el trabajo remoto.
07. Escribe un discurso corto para una reunión de equipo sobre el trabajo remoto.
08. Escribe un párrafo para una redacción escolar sobre el trabajo remoto.
09. Resume las ventajas y desventajas. Tema: el trabajo remoto.
10. Escribe una sección de boletín informativo sobre el trabajo remoto.
11. Escribe una entrada de blog breve (unas 200 palabras) sobre el ahorro personal.
12. Escribe un correo a mi equipo para anunciar novedades sobre el ahorro personal.
13. Escribe una publicación de LinkedIn sobre el ahorro personal.
14. Explica el ahorro personal a un principiante en dos párrafos.
15. Escribe la introducción de un informe sobre el ahorro personal.
16. Escribe la descripción de una app pensada para el ahorro personal.
17. Escribe un discurso corto para una reunión de equipo sobre el ahorro personal.
18. Escribe un párrafo para una redacción escolar sobre el ahorro personal.
19. Resume las ventajas y desventajas. Tema: el ahorro personal.
20. Escribe una sección de boletín informativo sobre el ahorro personal.

## French (`fr`)

01. Rédige un court article de blog (environ 200 mots) sur le télétravail.
02. Rédige un e-mail à mon équipe pour annoncer du nouveau sur le télétravail.
03. Rédige un post LinkedIn sur le télétravail.
04. Explique le télétravail à un débutant en deux paragraphes.
05. Rédige l'introduction d'un rapport sur le télétravail.
06. Rédige la description d'une application consacrée à le télétravail.
07. Rédige un court discours pour une réunion d'équipe sur le télétravail.
08. Rédige un paragraphe de rédaction scolaire sur le télétravail.
09. Résume les avantages et les inconvénients. Thème : le télétravail.
10. Rédige une rubrique de newsletter sur le télétravail.
11. Rédige un court article de blog (environ 200 mots) sur l'énergie renouvelable.
12. Rédige un e-mail à mon équipe pour annoncer du nouveau sur l'énergie renouvelable.
13. Rédige un post LinkedIn sur l'énergie renouvelable.
14. Explique l'énergie renouvelable à un débutant en deux paragraphes.
15. Rédige l'introduction d'un rapport sur l'énergie renouvelable.
16. Rédige la description d'une application consacrée à l'énergie renouvelable.
17. Rédige un court discours pour une réunion d'équipe sur l'énergie renouvelable.
18. Rédige un paragraphe de rédaction scolaire sur l'énergie renouvelable.
19. Résume les avantages et les inconvénients. Thème : l'énergie renouvelable.
20. Rédige une rubrique de newsletter sur l'énergie renouvelable.

## Portuguese (`pt`)

01. Escreva um post curto de blog (cerca de 200 palavras) sobre a educação online.
02. Escreva um e-mail para minha equipe com novidades sobre a educação online.
03. Escreva um post para o LinkedIn sobre a educação online.
04. Explique a educação online para um iniciante em dois parágrafos.
05. Escreva a introdução de um relatório sobre a educação online.
06. Escreva a descrição de um aplicativo voltado para a educação online.
07. Escreva um discurso curto para uma reunião de equipe sobre a educação online.
08. Escreva um parágrafo de redação escolar sobre a educação online.
09. Resuma os prós e os contras. Tema: a educação online.
10. Escreva uma seção de newsletter sobre a educação online.
11. Escreva um post curto de blog (cerca de 200 palavras) sobre a mobilidade urbana.
12. Escreva um e-mail para minha equipe com novidades sobre a mobilidade urbana.
13. Escreva um post para o LinkedIn sobre a mobilidade urbana.
14. Explique a mobilidade urbana para um iniciante em dois parágrafos.
15. Escreva a introdução de um relatório sobre a mobilidade urbana.
16. Escreva a descrição de um aplicativo voltado para a mobilidade urbana.
17. Escreva um discurso curto para uma reunião de equipe sobre a mobilidade urbana.
18. Escreva um parágrafo de redação escolar sobre a mobilidade urbana.
19. Resuma os prós e os contras. Tema: a mobilidade urbana.
20. Escreva uma seção de newsletter sobre a mobilidade urbana.

## Hindi (`hi`)

01. डिजिटल भुगतान पर लगभग 200 शब्दों का एक छोटा ब्लॉग पोस्ट लिखिए।
02. मेरी टीम को डिजिटल भुगतान से जुड़े बदलावों के बारे में बताने वाला एक ईमेल लिखिए।
03. डिजिटल भुगतान पर एक लिंक्डइन पोस्ट लिखिए।
04. डिजिटल भुगतान को किसी नए व्यक्ति को दो अनुच्छेदों में समझाइए।
05. डिजिटल भुगतान पर एक रिपोर्ट की भूमिका लिखिए।
06. डिजिटल भुगतान में मदद करने वाले एक ऐप का उत्पाद विवरण लिखिए।
07. टीम मीटिंग के लिए डिजिटल भुगतान पर एक छोटा भाषण लिखिए।
08. डिजिटल भुगतान पर स्कूल निबंध का एक अनुच्छेद लिखिए।
09. डिजिटल भुगतान के फ़ायदे और नुकसान संक्षेप में बताइए।
10. डिजिटल भुगतान पर एक न्यूज़लेटर का हिस्सा लिखिए।
11. स्वस्थ जीवनशैली पर लगभग 200 शब्दों का एक छोटा ब्लॉग पोस्ट लिखिए।
12. मेरी टीम को स्वस्थ जीवनशैली से जुड़े बदलावों के बारे में बताने वाला एक ईमेल लिखिए।
13. स्वस्थ जीवनशैली पर एक लिंक्डइन पोस्ट लिखिए।
14. स्वस्थ जीवनशैली को किसी नए व्यक्ति को दो अनुच्छेदों में समझाइए।
15. स्वस्थ जीवनशैली पर एक रिपोर्ट की भूमिका लिखिए।
16. स्वस्थ जीवनशैली में मदद करने वाले एक ऐप का उत्पाद विवरण लिखिए।
17. टीम मीटिंग के लिए स्वस्थ जीवनशैली पर एक छोटा भाषण लिखिए।
18. स्वस्थ जीवनशैली पर स्कूल निबंध का एक अनुच्छेद लिखिए।
19. स्वस्थ जीवनशैली के फ़ायदे और नुकसान संक्षेप में बताइए।
20. स्वस्थ जीवनशैली पर एक न्यूज़लेटर का हिस्सा लिखिए।

## Marathi (`mr`)

01. शेती तंत्रज्ञान या विषयावर सुमारे 200 शब्दांचा एक छोटा ब्लॉग लेख लिहा.
02. माझ्या टीमला शेती तंत्रज्ञान बद्दलच्या बदलांची माहिती देणारा एक ईमेल लिहा.
03. शेती तंत्रज्ञान या विषयावर एक लिंक्डइन पोस्ट लिहा.
04. शेती तंत्रज्ञान हा विषय नवशिक्याला दोन परिच्छेदांत समजावून सांगा.
05. शेती तंत्रज्ञान या विषयावरील अहवालाची प्रस्तावना लिहा.
06. शेती तंत्रज्ञान साठी मदत करणाऱ्या ॲपचे उत्पादन वर्णन लिहा.
07. टीम मीटिंगसाठी शेती तंत्रज्ञान या विषयावर एक छोटे भाषण लिहा.
08. शेती तंत्रज्ञान या विषयावर शालेय निबंधाचा एक परिच्छेद लिहा.
09. शेती तंत्रज्ञान चे फायदे आणि तोटे थोडक्यात सांगा.
10. शेती तंत्रज्ञान या विषयावर न्यूजलेटरचा एक भाग लिहा.
11. पाणी बचत या विषयावर सुमारे 200 शब्दांचा एक छोटा ब्लॉग लेख लिहा.
12. माझ्या टीमला पाणी बचत बद्दलच्या बदलांची माहिती देणारा एक ईमेल लिहा.
13. पाणी बचत या विषयावर एक लिंक्डइन पोस्ट लिहा.
14. पाणी बचत हा विषय नवशिक्याला दोन परिच्छेदांत समजावून सांगा.
15. पाणी बचत या विषयावरील अहवालाची प्रस्तावना लिहा.
16. पाणी बचत साठी मदत करणाऱ्या ॲपचे उत्पादन वर्णन लिहा.
17. टीम मीटिंगसाठी पाणी बचत या विषयावर एक छोटे भाषण लिहा.
18. पाणी बचत या विषयावर शालेय निबंधाचा एक परिच्छेद लिहा.
19. पाणी बचत चे फायदे आणि तोटे थोडक्यात सांगा.
20. पाणी बचत या विषयावर न्यूजलेटरचा एक भाग लिहा.

## Chinese (`zh`)

01. 写一篇关于人工智能在教育中的应用的短博客文章（200字左右）。
02. 给我的团队写一封邮件，说明人工智能在教育中的应用方面的最新安排。
03. 写一条关于人工智能在教育中的应用的领英帖子。
04. 用两段话向初学者解释人工智能在教育中的应用。
05. 为一份关于人工智能在教育中的应用的报告写引言。
06. 为一款与人工智能在教育中的应用有关的应用写产品介绍。
07. 为团队会议写一段关于人工智能在教育中的应用的简短讲话。
08. 写一段关于人工智能在教育中的应用的学校作文。
09. 简要总结人工智能在教育中的应用的利与弊。
10. 为通讯写一个关于人工智能在教育中的应用的栏目。
11. 写一篇关于城市垃圾分类的短博客文章（200字左右）。
12. 给我的团队写一封邮件，说明城市垃圾分类方面的最新安排。
13. 写一条关于城市垃圾分类的领英帖子。
14. 用两段话向初学者解释城市垃圾分类。
15. 为一份关于城市垃圾分类的报告写引言。
16. 为一款与城市垃圾分类有关的应用写产品介绍。
17. 为团队会议写一段关于城市垃圾分类的简短讲话。
18. 写一段关于城市垃圾分类的学校作文。
19. 简要总结城市垃圾分类的利与弊。
20. 为通讯写一个关于城市垃圾分类的栏目。

## Japanese (`ja`)

01. リモートワークについて、200字程度の短いブログ記事を書いてください。
02. リモートワークに関するお知らせを、チーム宛てのメールとして書いてください。
03. リモートワークについてのLinkedIn投稿を書いてください。
04. リモートワークを初心者向けに2段落で説明してください。
05. リモートワークに関する報告書の導入部分を書いてください。
06. リモートワークをサポートするアプリの製品説明を書いてください。
07. チーム会議で話す、リモートワークについての短いスピーチを書いてください。
08. リモートワークをテーマにした学校の作文を1段落書いてください。
09. リモートワークのメリットとデメリットを簡潔にまとめてください。
10. ニュースレターの、リモートワークに関するコーナーを書いてください。
11. 健康的な食生活について、200字程度の短いブログ記事を書いてください。
12. 健康的な食生活に関するお知らせを、チーム宛てのメールとして書いてください。
13. 健康的な食生活についてのLinkedIn投稿を書いてください。
14. 健康的な食生活を初心者向けに2段落で説明してください。
15. 健康的な食生活に関する報告書の導入部分を書いてください。
16. 健康的な食生活をサポートするアプリの製品説明を書いてください。
17. チーム会議で話す、健康的な食生活についての短いスピーチを書いてください。
18. 健康的な食生活をテーマにした学校の作文を1段落書いてください。
19. 健康的な食生活のメリットとデメリットを簡潔にまとめてください。
20. ニュースレターの、健康的な食生活に関するコーナーを書いてください。
