# baran-codeindex — a queryable index of your codebase

**Turn any codebase into a queryable knowledge graph — locally, in seconds,
with zero embeddings, zero API keys and zero uploads.**

Demand for codebase-understanding tools is measured in the hundreds of
thousands of stars on GitHub (knowledge-graph-for-codebase is one of the
hottest categories among AI builders). `baran-codeindex` is the lean,
dependency-free core of that idea: an original stdlib indexer you can run
anywhere, including air-gapped machines.

```bash
python3 baranindex.py index ~/my-project
python3 baranindex.py query "auth login"
# [3] src/api.py
#      handle_login
# [3] src/auth.py
#      login_user

python3 baranindex.py stats          # files, symbols, edges, hub files
python3 baranindex.py deps src/auth.py   # imports + imported-by
```

## How it works

- Walks Python / JS / TS / Markdown files (skips `.git`, `node_modules`,
  venvs, build output).
- Extracts symbols (`def`/`class`, `function`/`class`/arrow exports,
  Markdown headings) and imports (`import`/`from`, ES imports, `require`).
- Resolves import strings to indexed files by module tail, producing a
  directed graph. Output is one readable `index.json`
  (default `.baranindex/index.json`) — delete it any time.
- No embeddings, no LLM, no network. Deterministic and fast on monorepos
  with tens of thousands of files.

## Honest scope

Heuristic parsing (regex-based), not a compiler AST: dynamic imports and
re-exports may be missed, and edges are best-effort by module name. That
is the deliberate trade for zero dependencies and instant runs.

Requirements: Python 3.8+ standard library only.

Tests: `python3 -m unittest -v`  (6 tests, offline)

MIT © 2026 Baran Avisat <baranavisat@gmail.com>

---

## العربية

**حوّل أي قاعدة كود إلى فهرس قابل للاستعلام — محلياً في ثوانٍ، بلا تضمينات ذكية وبلا مفاتيح وبلا رفع أي شيء.**

يفهرس `baran-codeindex` ملفات Python وJavaScript/TypeScript وMarkdown: الرموز (دوال وفئات)، الاستيرادات، وحواف الرسم البياني بين الملفات، في ملف JSON واحد مقروء. الأوامر: `index` للفهرسة، `query` للبحث ranked بالرموز، `stats` لأهم الملفات المركزية (hubs)، و`deps` للاستيرادات والاعتماد العكسي. تحليل استدلالي خفيف عمداً مقابل صفر تبعيات وسرعة فورية. مكتبة Python المعيارية فقط.

رخصة MIT © 2026 Baran Avisat.
