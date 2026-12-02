"""
ragas_eval.py: the four RAGAS metrics from the lecture (Es et al., EACL 2024), plus answer correctness.

  faithfulness        claims in the answer that can be inferred from the contexts / all claims
  answer relevancy    mean cosine between the question and questions written back from the answer
  context precision   Σ_k (precision@k · v_k) / (relevant contexts in the top K),  v_k = 1 if context k is relevant
  context recall      ground-truth sentences that can be attributed to the contexts / all ground-truth sentences
  answer correctness  0.75 · factual F1 (overlap with the ground truth) + 0.25 · semantic similarity

Two judges:
  LLM       the RAGAS method: the LLM splits the answer into claims and checks each one, writes questions
            from the answer, and attributes ground-truth sentences to the contexts.
  Offline   no API key: a claim (sentence) counts as supported when at least τ of its content words occur in the
            contexts; answer relevancy is cosine(question, answer). Word overlap cannot see negations or
            paraphrases the way an LLM judge can, so treat these numbers as approximations.

The `ragas` package itself needs an LLM API key (as the lecture's code says); this module computes the same
definitions directly so every intermediate step can be shown. This module does not depend on Streamlit.
"""

from __future__ import annotations

import re

import numpy as np

import textutil as T
from engine import Engine

CLAIMS_PROMPT = """Pecah jawaban berikut menjadi pernyataan-pernyataan (klaim) sederhana yang berdiri sendiri, lalu
untuk setiap klaim nilai apakah klaim itu dapat disimpulkan dari konteks (1) atau tidak (0).

Konteks:
{contexts}

Jawaban: {answer}

Balas JSON: {{"claims": ["...", ...], "verdicts": [1 atau 0, ...]}}"""

QGEN_PROMPT = """Tulis {n} pertanyaan berbeda yang jawabannya adalah teks berikut, dalam bahasa teks itu.

Jawaban: {answer}

Balas JSON: {{"questions": ["...", ...]}}"""

RECALL_PROMPT = """Untuk setiap kalimat jawaban referensi, nilai apakah kalimat itu dapat ditemukan atau
disimpulkan dari konteks (1) atau tidak (0).

Konteks:
{contexts}

Kalimat referensi:
{sentences}

Balas JSON: {{"verdicts": [1 atau 0, ...]}}"""

SLIDE_EXAMPLE = {
    "question": ["Apa itu information retrieval?", "Bagaimana cara kerja BM25?"],
    "answer": ["IR adalah ilmu pencarian dokumen relevan dari koleksi besar.",
               "BM25 menggunakan term frequency dengan saturation dan length norm."],
    "contexts": [["Information retrieval is the activity of finding relevant materials."],
                 ["BM25 is a ranking function based on TF-IDF with saturation."]],
    "ground_truth": ["IR adalah proses menemukan material yang relevan dari koleksi besar.",
                     "BM25 ranking function menggunakan TF saturation dan document length normalization."],
}


def _ctx(contexts: list[str], limit: int = 6000) -> str:
    return "\n\n".join(f"[{i}] {c}" for i, c in enumerate(contexts, 1))[:limit]


def support_ratio(sentence: str, contexts: list[str]) -> float:
    pool = set().union(*(T.content_words(c) for c in contexts)) if contexts else set()
    w = T.content_words(sentence)
    return len(w & pool) / len(w) if w else 0.0


def faithfulness(eng: Engine, answer: str, contexts: list[str], use_llm: bool, tau: float = 0.6) -> dict:
    if not answer.strip():
        return {"score": 0.0, "claims": [], "verdicts": []}
    answer = re.sub(r"\s*\[\d+\]", "", answer)
    if use_llm and eng.has_llm and contexts:
        js = eng.llm_json(CLAIMS_PROMPT.format(contexts=_ctx(contexts), answer=answer), 600, "faithfulness") or {}
        claims, verdicts = js.get("claims") or [], js.get("verdicts") or []
        if claims and len(verdicts) == len(claims):
            v = [int(bool(int(x))) for x in verdicts]
            return {"score": float(np.mean(v)), "claims": claims, "verdicts": v}
    claims = T.sentences(answer) or [answer]
    ratios = [support_ratio(c, contexts) for c in claims]
    v = [int(r >= tau) for r in ratios]
    return {"score": float(np.mean(v)) if v else 0.0, "claims": claims, "verdicts": v, "ratios": ratios}


def answer_relevancy(eng: Engine, question: str, answer: str, use_llm: bool, n: int = 3) -> dict:
    if not answer.strip():
        return {"score": 0.0, "questions": []}
    answer = re.sub(r"\s*\[\d+\]", "", answer)
    if use_llm and eng.has_llm:
        js = eng.llm_json(QGEN_PROMPT.format(n=n, answer=answer), 300, "answer relevancy") or {}
        qs = [q for q in (js.get("questions") or []) if isinstance(q, str) and q.strip()]
        if qs:
            sims = eng.enc.queries(qs) @ eng.enc.queries([question])[0]
            return {"score": float(np.clip(np.mean(sims), 0, 1)), "questions": qs, "sims": [float(s) for s in sims]}
    s = float(eng.enc.queries([question])[0] @ eng.enc.passages([answer])[0])
    return {"score": float(np.clip(s, 0, 1)), "questions": [], "sims": [s]}


def context_precision(flags: list[bool]) -> float:
    hits, total = 0, 0.0
    for k, rel in enumerate(flags, 1):
        if rel:
            hits += 1
            total += hits / k
    return total / hits if hits else 0.0


def context_recall(eng: Engine, ground_truth: str, contexts: list[str], use_llm: bool, tau: float = 0.6) -> dict:
    sents = T.sentences(ground_truth) or [ground_truth]
    if not contexts:
        return {"score": 0.0, "sentences": sents, "verdicts": [0] * len(sents)}
    if use_llm and eng.has_llm:
        js = eng.llm_json(RECALL_PROMPT.format(contexts=_ctx(contexts), sentences="\n".join(
            f"{i}. {s}" for i, s in enumerate(sents, 1))), 300, "context recall") or {}
        v = js.get("verdicts") or []
        if len(v) == len(sents):
            v = [int(bool(int(x))) for x in v]
            return {"score": float(np.mean(v)), "sentences": sents, "verdicts": v}
    ratios = [support_ratio(s, contexts) for s in sents]
    v = [int(r >= tau) for r in ratios]
    return {"score": float(np.mean(v)), "sentences": sents, "verdicts": v, "ratios": ratios}


def answer_correctness(eng: Engine, answer: str, ground_truth: str) -> dict:
    a, g = T.content_words(re.sub(r"\s*\[\d+\]", "", answer)), T.content_words(ground_truth)
    tp = len(a & g)
    p = tp / len(a) if a else 0.0
    r = tp / len(g) if g else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    sem = float(np.clip(eng.enc.passages([answer or " "])[0] @ eng.enc.passages([ground_truth])[0], 0, 1))
    return {"score": 0.75 * f1 + 0.25 * sem, "f1": f1, "semantic": sem}


def evaluate_one(eng: Engine, question: str, res: dict, ground_truth: str, gold_books: list[str],
                 use_llm: bool) -> dict:
    gold = set(gold_books)
    flags = [h.get("title") in gold or any(g in h.get("text", "") for g in gold) for h in res["hits"]] if gold else []
    f = faithfulness(eng, res["answer"], res["contexts"], use_llm)
    ar = answer_relevancy(eng, question, res["answer"], use_llm)
    cr = context_recall(eng, ground_truth, res["contexts"], use_llm)
    ac = answer_correctness(eng, res["answer"], ground_truth)
    return {"faithfulness": f["score"], "answer_relevancy": ar["score"],
            "context_precision": context_precision(flags) if gold_books else np.nan,
            "context_recall": cr["score"], "answer_correctness": ac["score"],
            "_detail": {"faithfulness": f, "answer_relevancy": ar, "context_recall": cr, "answer_correctness": ac,
                        "flags": flags}}
