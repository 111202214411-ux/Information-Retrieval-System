"""
crag.py: Corrective RAG (Yan et al., 2024), evaluate the retrieved documents before generating.

    1. Retrieve documents with the standard retriever.
    2. A retrieval evaluator scores each document; with an upper and a lower threshold the retrieval is
       Correct      (at least one document above the upper threshold)  -> refine and use
       Incorrect    (every document below the lower threshold)         -> web search instead
       Ambiguous    (anything else)                                    -> combine both
    3. Knowledge refinement: split documents into "strips" (sentences), keep the strips that are relevant.
    4. Generate from the refined knowledge.

The paper's evaluator is a fine-tuned T5-large. Here it is an LLM asked for a score, or, without an API key,
word coverage of the question with a title check. The web search uses the Wikipedia API (no key needed).

This module does not depend on Streamlit.
"""

from __future__ import annotations

import re

import numpy as np
import requests

import textutil as T
from engine import Engine, asked_titles, result

USER_AGENT = "InformationRetrievalLab/1.0 (STKI course project; Streamlit app)"

EVAL_PROMPT = """Anda adalah retrieval evaluator. Beri setiap dokumen skor 0.0-1.0: seberapa yakin dokumen itu
memuat informasi untuk menjawab pertanyaan (1.0 = jawabannya ada di dokumen; 0.0 = tidak membantu sama sekali,
misalnya membahas buku lain).

Pertanyaan: {question}

{docs}

Balas JSON: {{"scores": [skor dokumen 1, skor dokumen 2, ...]}}"""

REWRITE_PROMPT = """Ubah pertanyaan berikut menjadi kueri pencarian web yang singkat (3-6 kata kunci, tanpa tanda baca).
Pertanyaan: {question}
Kueri:"""


def evaluate_docs(eng: Engine, question: str, hits: list[dict], titles: list[str]) -> tuple[list[float], str]:
    if eng.has_llm and hits:
        docs = "\n\n".join(f"[{i}] ({h['title']})\n{h['text'][:900]}" for i, h in enumerate(hits, 1))
        js = eng.llm_json(EVAL_PROMPT.format(question=question, docs=docs), 300, "retrieval evaluator") or {}
        s = js.get("scores") if isinstance(js, dict) else None
        if isinstance(s, list) and len(s) == len(hits):
            return [float(np.clip(float(x), 0, 1)) for x in s], "LLM evaluator"
    known, unknown = asked_titles(question, titles)
    scores = []
    for h in hits:
        cov = T.coverage(question, h["text"] + " " + h["title"])
        if known:
            cov = max(cov, 0.9) if h["title"] in known else min(cov, 0.2)
        elif unknown:                                   # asks about a book that is not in the collection
            cov = min(cov, 0.2)
        scores.append(float(cov))
    how = "word coverage"
    if known:
        how += " + title check (" + ", ".join(known) + ")"
    elif unknown:
        how += " + title check (“" + "”, “".join(unknown) + "” is not in the collection)"
    return scores, how


def classify(scores: list[float], upper: float, lower: float) -> tuple[str, list[str]]:
    labels = ["Correct" if s >= upper else "Incorrect" if s < lower else "Ambiguous" for s in scores]
    if any(l == "Correct" for l in labels):
        return "Correct", labels
    if all(l == "Incorrect" for l in labels):
        return "Incorrect", labels
    return "Ambiguous", labels


def refine(eng: Engine, question: str, docs: list[dict], keep: int = 6, min_score: float = 0.15) -> list[dict]:
    """Decompose into strips (sentences), score each strip, keep the best ones in their original order."""
    strips = []
    for d in docs:
        for s in T.sentences(d["text"], 15):
            strips.append({"text": s, "title": d["title"], "kind_label": d.get("kind_label", "web")})
    if not strips:
        return []
    cos = eng.cos(question, [s["text"] for s in strips])
    for s, c in zip(strips, cos):
        s["coverage"] = T.coverage(question, s["text"] + " " + s["title"])
        s["cosine"] = float(c)
    lo, hi = float(cos.min()), float(cos.max())
    for s in strips:
        s["score"] = 0.6 * s["coverage"] + 0.4 * ((s["cosine"] - lo) / (hi - lo) if hi > lo else 0)
    best = sorted(range(len(strips)), key=lambda i: -strips[i]["score"])[:keep]
    return [strips[i] for i in sorted(best) if strips[i]["score"] >= min_score] or [strips[best[0]]]


def rewrite_query(eng: Engine, question: str) -> str:
    if eng.has_llm:
        q = eng.llm(REWRITE_PROMPT.format(question=question), 40, temperature=0.0, purpose="query rewrite")
        q = re.sub(r"[\"'`]", "", q.splitlines()[0] if q else "").strip()
        if q:
            return q
    return " ".join(w for w in T.words(question) if w not in T.STOP)


def wikipedia_search(query: str, langs=("id", "en"), n: int = 2, timeout: float = 8.0) -> tuple[list[dict], str]:
    """Search Wikipedia and return the introduction of the top pages. Returns (pages, error message or "")."""
    err = ""
    for lang in langs:
        api = f"https://{lang}.wikipedia.org/w/api.php"
        try:
            r = requests.get(api, params={"action": "query", "list": "search", "srsearch": query, "srlimit": n,
                                          "format": "json"}, headers={"User-Agent": USER_AGENT}, timeout=timeout)
            r.raise_for_status()
            found = [x["title"] for x in r.json().get("query", {}).get("search", [])]
            if not found:
                continue
            r2 = requests.get(api, params={"action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1,
                                           "titles": "|".join(found), "format": "json", "redirects": 1},
                              headers={"User-Agent": USER_AGENT}, timeout=timeout)
            r2.raise_for_status()
            pages = r2.json().get("query", {}).get("pages", {}).values()
            out = [{"title": f"Wikipedia ({lang}): {p['title']}", "text": (p.get("extract") or "")[:2500],
                    "kind_label": "web", "url": f"https://{lang}.wikipedia.org/wiki/{p['title'].replace(' ', '_')}"}
                   for p in pages if p.get("extract")]
            if out:
                return out, ""
        except Exception as e:                       # offline, blocked, timeout, …
            err = f"could not reach {lang}.wikipedia.org ({type(e).__name__})"
    return [], err or "no results"


def run(eng: Engine, question: str, titles: list[str], upper: float = 0.6, lower: float = 0.3,
        web: bool = True, search=wikipedia_search) -> dict:
    c0 = eng.calls
    hits = eng.retrieve(question)
    scores, how = evaluate_docs(eng, question, hits, titles)
    action, labels = classify(scores, upper, lower)
    steps = [{"step": "1. Retrieve", "detail": f"top-{len(hits)}: " + ", ".join(h["title"] for h in hits)},
             {"step": "2. Evaluate", "detail": f"{how}; upper {upper}, lower {lower} → **{action}**"}]
    internal, external, web_query, web_err = [], [], "", ""
    if action in ("Correct", "Ambiguous"):
        keep = [h for h, l in zip(hits, labels) if l != "Incorrect"] if action == "Ambiguous" else \
               [h for h, l in zip(hits, labels) if l == "Correct"]
        internal = refine(eng, question, keep)
        steps.append({"step": "3. Refine", "detail": f"{sum(len(T.sentences(h['text'], 15)) for h in keep)} strips "
                                                     f"from {len(keep)} documents → kept {len(internal)}"})
    if action in ("Incorrect", "Ambiguous"):
        web_query = rewrite_query(eng, question)
        if web:
            pages, web_err = search(web_query)
            external = refine(eng, question, pages, keep=5) if pages else []
            steps.append({"step": "3. Web search", "detail": f"query “{web_query}” → {len(pages)} pages"
                          + (f" ({web_err})" if web_err else "") + f" → kept {len(external)} strips"})
        else:
            steps.append({"step": "3. Web search", "detail": "turned off"})
    knowledge = internal + external
    ctx = [{"title": s["title"], "kind_label": s["kind_label"], "text": s["text"]} for s in knowledge]
    answer, mode = eng.generate(question, ctx, 2)
    steps.append({"step": "4. Generate", "detail": f"from {len(internal)} internal + {len(external)} web strips"})
    return result("CRAG", answer, ctx, steps, eng, c0, mode, action=action, labels=labels, scores=scores,
                  all_hits=hits, internal=internal, external=external, web_query=web_query, web_error=web_err)
