"""
selfrag.py: Self-RAG (Asai et al., ICLR 2024), adaptive retrieval with reflection tokens.

    1. [Retrieve]  is retrieval needed for this question?            Yes / No
    2. if Yes:     retrieve top-k documents D = {d1, …, dk}
       a. [IsRel]  for each d_i: is it relevant to the question?      Relevant / Irrelevant
       b.          generate an answer y_i from each relevant d_i
       c. [IsSup]  is y_i supported by d_i?                           Fully / Partially / No support
       d. [IsUse]  how useful is y_i as an answer?                    5 / 4 / 3 / 2 / 1
    3. select the y_i with the best combined reflection score
    4. if No:      answer directly, without retrieval

The real Self-RAG model was fine-tuned to write these tokens itself. Here the same decisions are made by
prompting an LLM as a critic (one call per step, all documents in one call), or, without an API key, by
transparent heuristics: word coverage of the question and cosine similarity.

This module does not depend on Streamlit.
"""

from __future__ import annotations

import numpy as np

import llm as L
import textutil as T
from engine import Engine, asked_titles, mentioned_titles, result

SUP_VALUE = {"Fully supported": 1.0, "Partially supported": 0.5, "No support": 0.0}
COLLECTION_HINTS = {"buku", "novel", "komik", "manga", "pengarang", "penulis", "karya", "terbit", "penerbit", "tokoh",
                    "cerita", "kisah", "judul", "seri", "koleksi", "bab", "book", "author", "character", "chapter",
                    "story", "novelis", "sinopsis"}

RETRIEVE_PROMPT = """Anda menilai apakah sebuah pertanyaan perlu mencari di koleksi buku Bookshelf (58 buku: novel
Indonesia, sastra lama Balai Pustaka, komik/manga, dan klasik dunia, dengan sinopsis dan beberapa teks lengkap).
Pertanyaan umum (hitungan, salam, pengetahuan umum yang tidak tentang buku) tidak perlu retrieval.

Pertanyaan: {question}

Balas JSON: {{"retrieve": "Yes" atau "No", "reason": "alasan singkat"}}"""

ISREL_PROMPT = """Untuk setiap dokumen bernomor, nilai apakah dokumen itu relevan untuk menjawab pertanyaan
(memuat informasi yang dibutuhkan, bukan sekadar topik yang mirip).

Pertanyaan: {question}

{docs}

Balas JSON: {{"items": [{{"doc": 1, "relevant": true, "score": 0.0-1.0}}, ...]}} untuk semua dokumen."""

GEN_PROMPT = """Jawab pertanyaan HANYA berdasarkan dokumen ini, singkat (1-2 kalimat), dalam bahasa pertanyaan.
Jika dokumen tidak memuat jawabannya, katakan itu.

Dokumen ({title}):
{text}

Pertanyaan: {question}
Jawaban:"""

CRITIC_PROMPT = """Nilai setiap kandidat jawaban terhadap dokumennya sendiri dan terhadap pertanyaan.
issup: "Fully supported", "Partially supported", atau "No support" (apakah isi jawaban didukung dokumen).
isuse: 1-5 (seberapa berguna jawaban itu untuk pertanyaan; 5 = menjawab lengkap).

Pertanyaan: {question}

{items}

Balas JSON: {{"items": [{{"candidate": 1, "issup": "...", "isuse": 1-5}}, ...]}}"""


def decide_retrieve(eng: Engine, question: str, titles: list[str], sim_threshold: float) -> dict:
    top = eng.retrieve(question, 1)
    sim = top[0]["score"] if top else 0.0
    mentioned, unknown = asked_titles(question, titles)
    mentioned = mentioned + unknown
    hints = sorted(set(T.words(question)) & COLLECTION_HINTS)
    if eng.has_llm:
        js = eng.llm_json(RETRIEVE_PROMPT.format(question=question), 200, "[Retrieve]") or {}
        yes = str(js.get("retrieve", "Yes")).lower().startswith("y")
        reason = js.get("reason", "")
        how = "LLM critic"
    else:
        yes = bool(mentioned or hints or sim >= sim_threshold)
        parts = []
        if mentioned:
            parts.append("mentions " + ", ".join(mentioned))
        if hints:
            parts.append("book words: " + ", ".join(hints))
        parts.append(f"top-1 cosine {sim:.3f} {'≥' if sim >= sim_threshold else '<'} {sim_threshold}")
        reason = "; ".join(parts)
        how = "heuristic"
    return {"retrieve": "Yes" if yes else "No", "reason": reason, "how": how, "top_sim": sim}


def judge_relevance(eng: Engine, question: str, hits: list[dict], titles: list[str], rel_threshold: float) -> list[dict]:
    if eng.has_llm:
        docs = "\n\n".join(f"[{i}] ({h['title']} · {h['kind_label']})\n{h['text'][:900]}" for i, h in enumerate(hits, 1))
        js = eng.llm_json(ISREL_PROMPT.format(question=question, docs=docs), 400, "[IsRel]") or {}
        items = {int(x.get("doc", i + 1)): x for i, x in enumerate(js.get("items", []) if isinstance(js, dict) else [])}
        out = []
        for i, h in enumerate(hits, 1):
            x = items.get(i, {})
            score = float(x.get("score", 1.0 if x.get("relevant") else 0.0) or 0.0)
            out.append({"relevant": bool(x.get("relevant", score >= 0.5)), "score": score, "how": "LLM critic"})
        return out
    known, unknown = asked_titles(question, titles)
    out = []
    for h in hits:
        cov = T.coverage(question, h["text"] + " " + h["title"])
        score = cov
        if known:
            score = max(cov, 0.9) if h["title"] in known else min(cov, 0.3)
        elif unknown:                                   # asks about a book that is not in the collection
            score = min(cov, 0.2)
        out.append({"relevant": score >= rel_threshold, "score": float(score), "how": "word coverage"
                    + (" + title check" if known or unknown else "")})
    return out


def calibrate(eng: Engine, queries: list[str], pct: float = 10) -> float:
    """Retrieval threshold for the heuristic [Retrieve]: the 10th percentile of the top-1 similarity of
    questions that are known to be about the collection. Cosine values differ a lot between models
    (e5 rarely goes below 0.7, LSA often does), so a fixed number would not work for all of them."""
    sims = [eng.retrieve(q, 1)[0]["score"] for q in queries]
    return float(np.percentile(sims, pct))


def run(eng: Engine, question: str, titles: list[str], sim_threshold: float = 0.3, rel_threshold: float = 0.4,
        w_rel: float = 1.0, w_sup: float = 1.0, w_use: float = 0.5, force_retrieve: bool | None = None) -> dict:
    c0 = eng.calls
    steps = []
    dec = decide_retrieve(eng, question, titles, sim_threshold)
    if force_retrieve is not None:
        dec = {**dec, "retrieve": "Yes" if force_retrieve else "No", "reason": "forced in the app"}
    steps.append({"token": "[Retrieve]", "value": dec["retrieve"], "detail": dec["reason"], "how": dec["how"]})
    if dec["retrieve"] == "No":
        answer, mode = eng.generate(question, [])
        steps.append({"token": "—", "value": "answer directly", "detail": "no retrieval", "how": mode})
        return result("Self-RAG", answer, [], steps, eng, c0, mode, decision=dec, candidates=[])

    hits = eng.retrieve(question)
    rel = judge_relevance(eng, question, hits, titles, rel_threshold)
    for h, r in zip(hits, rel):
        steps.append({"token": "[IsRel]", "value": "Relevant" if r["relevant"] else "Irrelevant",
                      "detail": f"{h['title']} · score {r['score']:.2f}", "how": r["how"]})
    cands = [(h, r) for h, r in zip(hits, rel) if r["relevant"]]
    if not cands:
        steps.append({"token": "—", "value": "no relevant document", "detail": "answer without context", "how": ""})
        answer, mode = eng.generate(question, [])
        return result("Self-RAG", answer, [], steps, eng, c0, mode, decision=dec, candidates=[], relevance=rel)

    # b. one answer per relevant document
    candidates = []
    for h, r in cands:
        if eng.has_llm:
            y = eng.llm(GEN_PROMPT.format(title=h["title"], text=h["text"][:1500], question=question), 250,
                        purpose="generate y_i")
        else:
            y = L.extractive_answer(question, [h], eng.enc.queries, eng.enc.passages, 1)["text"].replace(" [1]", "")
        candidates.append({"doc": h, "rel": r, "answer": y})

    # c, d. critique every candidate
    if eng.has_llm:
        items = "\n\n".join(f"Kandidat {i} (dokumen: {c['doc']['title']})\nDokumen: {c['doc']['text'][:700]}\n"
                            f"Jawaban: {c['answer']}" for i, c in enumerate(candidates, 1))
        js = eng.llm_json(CRITIC_PROMPT.format(question=question, items=items), 500, "[IsSup] + [IsUse]") or {}
        got = {int(x.get("candidate", i + 1)): x for i, x in enumerate(js.get("items", []) if isinstance(js, dict) else [])}
        for i, c in enumerate(candidates, 1):
            x = got.get(i, {})
            sup = str(x.get("issup", "Partially supported"))
            c["issup"] = next((k for k in SUP_VALUE if k.split()[0].lower() in sup.lower()), "Partially supported")
            c["isuse"] = int(np.clip(int(x.get("isuse", 3) or 3), 1, 5))
            c["how"] = "LLM critic"
    else:
        for c in candidates:
            sents = T.sentences(c["answer"]) or [c["answer"]]
            sup = float(np.mean([T.coverage(s, c["doc"]["text"]) for s in sents]))
            c["issup"] = "Fully supported" if sup >= 0.8 else "Partially supported" if sup >= 0.5 else "No support"
            c["isuse"] = int(np.clip(round(1 + 4 * T.coverage(question, c["answer"] + " " + c["doc"]["title"])), 1, 5))
            c["how"] = "word coverage"
    for i, c in enumerate(candidates, 1):
        c["score"] = (w_rel * c["rel"]["score"] + w_sup * SUP_VALUE[c["issup"]] + w_use * (c["isuse"] - 1) / 4)
        steps.append({"token": "[IsSup] [IsUse]", "value": f"{c['issup']} · {c['isuse']}/5",
                      "detail": f"y{i} from {c['doc']['title']} · combined {c['score']:.2f}", "how": c["how"]})
    best = max(candidates, key=lambda c: c["score"])
    steps.append({"token": "select", "value": f"y{candidates.index(best) + 1}", "detail": "highest combined score",
                  "how": f"{w_rel}·IsRel + {w_sup}·IsSup + {w_use}·IsUse"})
    return result("Self-RAG", best["answer"], [best["doc"]], steps, eng, c0, "llm" if eng.has_llm else "extractive",
                  decision=dec, candidates=candidates, relevance=rel, all_hits=hits)
