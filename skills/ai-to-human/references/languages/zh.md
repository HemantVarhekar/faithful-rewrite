# 中文 / Chinese (zh) - tier A-draft

Sources: reference.md R§9 (CSSN on "AI味"; Yage on translationese; Claude Code HQ checklist) and `zh.mined*` rules mined from HC3-Chinese with the slop-forensics method (R§4). Not yet reviewed by a native speaker.

## Keep
- Simplified vs Traditional characters exactly as the author used them (never convert).
- Full-width punctuation (，。！？「」).
- Arabic or Chinese numerals as written; the meaning check reads 三百二十五 = 325 and 3月14日.
- Negation: the script counts 不/没/无… only as a **REVIEW** signal (不 is also in 不同, 不过, 不断…). Check negations yourself in layer 2.

## Tells to fix (R§9)
| Pattern | Example | Instead |
|---|---|---|
| Hollow opener | 随着科技的不断发展… / 在当今社会… | 直接说重点 |
| Hollow significance | 具有重要意义 / 发挥着重要作用 / 赋能 / 助力 | 说清楚具体做了什么 |
| Connector stacking | 首先…其次…最后…总之… | 去掉大部分 |
| Stock connectors | 值得注意的是 / 由此可见 / 综上所述 | 直接说 |
| Contrast template | 不是……而是…… / 不仅……而且…… | 直接说结论 |
| Chatbot closing | 希望对您有所帮助 / 如果您有任何问题 | 删除 |
| English skeleton (Yage) | 抽象名词作主语、"接住"这类直译动词、过多的"进行了…" | 按中文习惯：动词为主、短句 |

## Example
Before: *随着科技的不断发展，沟通在每个组织中都发挥着重要作用。值得注意的是，团队需要深入探讨自己的工作方式。总之，良好的沟通具有重要意义。预算为2,500元。*
After: *团队之间说话直接，事情就推进得快。先看看你们现在是怎么干活的。预算为2,500元。*
