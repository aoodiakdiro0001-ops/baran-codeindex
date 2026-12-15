#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""baran-codeindex - a queryable index of a codebase, no embeddings needed.

    python3 baranindex.py index .                # writes .baranindex/index.json
    python3 baranindex.py query "auth login"     # ranked files+symbols
    python3 baranindex.py stats
    python3 baranindex.py deps src/api.py        # imports + imported-by

Indexes Python/JS/TS/Markdown files: symbols (functions, classes,
exports), imports, and simple name-resolution edges between files.
Everything is local stdlib parsing - no network, no API key, no LLM.

Original implementation by Baran Avisat (2026), MIT. Python 3.8+.
"""
import argparse
import json
import os
import re
import sys

CODE_EXTS = {".py", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs"}
TEXT_EXTS = {".md"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv",
             ".baranindex", "dist", "build", ".tox"}

PY_DEF = re.compile(r"^(?:async\s+def|def|class)\s+([A-Za-z_][\w]*)", re.M)
PY_IMPORT = re.compile(
    r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))", re.M)
JS_DEF = re.compile(
    r"(?:function\s+([A-Za-z_$][\w$]*)|class\s+([A-Za-z_$][\w$]*)|"
    r"(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?\()")
JS_IMPORT = re.compile(
    r"(?:from\s+['\"]([^'\"]+)['\"]|require\(\s*['\"]([^'\"]+)['\"]|"
    r"import\s*\(\s*['\"]([^'\"]+)['\"])")


def iter_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            ext = os.path.splitext(name)[1].lower()
            if ext in CODE_EXTS or ext in TEXT_EXTS:
                yield os.path.join(dirpath, name)


def read_text(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def extract_symbols(text, ext):
    out = []
    if ext == ".py":
        out = PY_DEF.findall(text)
    elif ext in CODE_EXTS:
        for groups in JS_DEF.findall(text):
            out.append(next(g for g in groups if g))
    elif ext == ".md":
        out = re.findall(r"^#{1,4}\s+(.+?)\s*$", text, re.M)
    seen, uniq = set(), []
    for s in out:
        if s not in seen:
            seen.add(s)
            uniq.append(s)
    return uniq


def extract_imports(text, ext):
    out = []
    if ext == ".py":
        for a, b in PY_IMPORT.findall(text):
            out.append(a or b)
    elif ext in CODE_EXTS:
        for groups in JS_IMPORT.findall(text):
            out.append(next(g for g in groups if g))
    return [i for i in out if i]


def resolve_edges(files):
    """Map import strings to indexed files (best-effort, by module tail)."""
    by_tail = {}
    for rel in files:
        stem = os.path.splitext(os.path.basename(rel))[0]
        by_tail.setdefault(stem, rel)
        mod = rel.replace(os.sep, ".")
        by_tail.setdefault(os.path.splitext(mod)[0], rel)
    edges = {}
    for rel, info in files.items():
        targets = set()
        for imp in info["imports"]:
            tail = imp.split("/")[-1].split(".")[-1]
            hit = by_tail.get(imp) or by_tail.get(tail)
            if hit and hit != rel:
                targets.add(hit)
        edges[rel] = sorted(targets)
    return edges


def build_index(root):
    root = os.path.abspath(root)
    files = {}
    for path in iter_files(root):
        rel = os.path.relpath(path, root)
        ext = os.path.splitext(path)[1].lower()
        text = read_text(path)
        files[rel] = {
            "symbols": extract_symbols(text, ext),
            "imports": extract_imports(text, ext),
            "lines": text.count("\n") + 1 if text else 0,
        }
    edges = resolve_edges(files)
    for rel, targets in edges.items():
        files[rel]["imports_files"] = targets
    return {"root": root, "files": files, "edges": edges}


def load_index(index_path):
    with open(index_path, encoding="utf-8") as fh:
        return json.load(fh)


def query_index(index, terms):
    terms = [w for t in terms for w in t.lower().split() if w]
    results = []
    for rel, info in index["files"].items():
        hay = (rel + " " + " ".join(info["symbols"]) + " "
               + " ".join(info["imports"])).lower()
        name_hay = os.path.basename(rel).lower()
        score = sum(hay.count(t) for t in terms)
        score += 5 * sum(name_hay.count(t) for t in terms)
        if score:
            matched = [s for s in info["symbols"]
                       if any(t in s.lower() for t in terms)]
            results.append({"file": rel, "score": score,
                            "symbols": matched[:8]})
    results.sort(key=lambda r: (-r["score"], r["file"]))
    return results


def stats_index(index):
    files = index["files"]
    imported_by = {}
    for src, targets in index["edges"].items():
        for t in targets:
            imported_by[t] = imported_by.get(t, 0) + 1
    hubs = sorted(imported_by.items(), key=lambda kv: -kv[1])[:10]
    return {
        "files": len(files),
        "symbols": sum(len(v["symbols"]) for v in files.values()),
        "edges": sum(len(v) for v in index["edges"].values()),
        "lines": sum(v["lines"] for v in files.values()),
        "hubs": [{"file": f, "imported_by": n} for f, n in hubs],
    }


def deps_of(index, rel):
    rel = rel.replace(os.sep, "/")
    files = index["files"]
    if rel not in files:
        # tolerate partial paths: match by suffix
        hits = [k for k in files if k.endswith(rel)]
        if len(hits) == 1:
            rel = hits[0]
        else:
            return {"file": rel, "imports_files": [], "imported_by": []}
    imported_by = sorted(src for src, tgts in index["edges"].items()
                         if rel in tgts)
    return {"file": rel,
            "imports_files": files[rel].get("imports_files", []),
            "imported_by": imported_by}


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="baranindex",
        description="Queryable codebase index (symbols + import graph).")
    default_index = os.path.join(".baranindex", "index.json")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("index", help="build index for a folder")
    p.add_argument("folder", nargs="?", default=".")
    p.add_argument("--out", default=default_index)

    p = sub.add_parser("query", help="search files/symbols by words")
    p.add_argument("words", nargs="+")
    p.add_argument("--index", default=default_index)
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("stats", help="index statistics + hub files")
    p.add_argument("--index", default=default_index)

    p = sub.add_parser("deps", help="imports / imported-by for one file")
    p.add_argument("file")
    p.add_argument("--index", default=default_index)

    args = ap.parse_args(argv)

    if args.cmd == "index":
        index = build_index(args.folder)
        out_dir = os.path.dirname(os.path.abspath(args.out))
        os.makedirs(out_dir, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(index, fh, ensure_ascii=False, indent=1)
        st = stats_index(index)
        print("indexed %d files, %d symbols, %d edges -> %s"
              % (st["files"], st["symbols"], st["edges"], args.out))
    elif args.cmd == "query":
        index = load_index(args.index)
        hits = query_index(index, args.words)[:args.limit]
        if args.json:
            print(json.dumps(hits, ensure_ascii=False, indent=2))
        elif not hits:
            print("no hits")
        else:
            for h in hits:
                syms = ", ".join(h["symbols"]) or "-"
                print("[%d] %s\n     %s" % (h["score"], h["file"], syms))
    elif args.cmd == "stats":
        print(json.dumps(stats_index(load_index(args.index)),
                         ensure_ascii=False, indent=2))
    elif args.cmd == "deps":
        print(json.dumps(deps_of(load_index(args.index), args.file),
                         ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
