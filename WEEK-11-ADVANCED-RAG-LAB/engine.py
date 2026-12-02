"""
engine.py: what every RAG pattern in this lab shares: the index, the encoder, the LLM, and standard RAG.

Every pattern returns the same kind of result, so they can be compared and evaluated with RAGAS:

    {"answer": str, "contexts": [str, ...], "hits": [...], "steps": [...], "pattern": str, "llm_calls": int}

This module does not depend on Streamlit.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np

import embeddings as E
import llm as L
import retrieval as R
import textutil as T
from vectorstore import VectorStore


@dataclass
class Engine:
    store: VectorStore
    chunks: list[dict]
    enc: E.Encoder
    cfg: L.LLMConfig
    k: int = 4
    temperature: float = 0.0
    calls: int = 0
    log: list[dict] = field(default_factory=list)

    @property
    def has_llm(self) -> bool:
        return self.cfg.ready

    def retrieve(self, query: str, k: int | None = None, where: dict | None = None) -> list[dict]:
        return R.retrieve(self.store, self.chunks, query, k or self.k, where)

    def llm(self, prompt: str, max_tokens: int = 600, json_mode: bool = False, temperature: float | None = None,
            purpose: str = "") -> str:
        r = L.complete(self.cfg, prompt, self.temperature if temperature is None else temperature, max_tokens,
                       json_mode=json_mode)
        self.calls += 1
        self.log.append({"purpose": purpose, "seconds": r.seconds, "tokens": r.usage.get("total_tokens")})
        return r.text

    def llm_json(self, prompt: str, max_tokens: int = 500, purpose: str = "") -> dict | list | None:
        return L.parse_json(self.llm(prompt, max_tokens, json_mode=True, temperature=0.0, purpose=purpose))

    def cos(self, a: str, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros(0)
        return self.enc.passages(texts) @ self.enc.queries([a])[0]

    def generate(self, question: str, contexts: list[dict], n_sentences: int = 2) -> tuple[str, str]:
        """(answer, mode). contexts: dicts with "title", "kind_label", "text"."""
        if not contexts:
            if self.has_llm:
                return self.llm(L.NO_RAG_TEMPLATE.format(question=question), 400, purpose="answer"), "llm"
            return "Tidak ada konteks, dan tanpa LLM lab ini tidak bisa menjawab tanpa konteks.", "none"
        if self.has_llm:
            return self.llm(L.build_prompt(question, contexts), 700, purpose="answer"), "llm"
        ex = L.extractive_answer(question, contexts, self.enc.queries, self.enc.passages, n_sentences)
        return ex["text"], "extractive"


def result(pattern: str, answer: str, contexts: list[dict], steps: list[dict], eng: Engine, calls_before: int,
           mode: str, **extra) -> dict:
    return {"pattern": pattern, "answer": answer, "contexts": [c["text"] for c in contexts], "hits": contexts,
            "steps": steps, "llm_calls": eng.calls - calls_before, "mode": mode, **extra}


def standard_rag(eng: Engine, question: str, k: int | None = None) -> dict:
    c0 = eng.calls
    hits = eng.retrieve(question, k)
    answer, mode = eng.generate(question, hits)
    steps = [{"step": "Retrieve", "detail": f"top-{len(hits)} by cosine, always"},
             {"step": "Generate", "detail": "LLM with all retrieved chunks" if mode == "llm" else "extractive"}]
    return result("Standard RAG", answer, hits, steps, eng, c0, mode)


def context_precision_by_k(eng: Engine, questions: list[dict], ks=range(1, 11)) -> list[dict]:
    """Share of the top-k chunks that come from a correct book, averaged over questions (context dilution)."""
    out = []
    for q in questions:
        gold = set(q["books"])
        hits = eng.retrieve(q["question"], max(ks))
        flags = [h["title"] in gold for h in hits]
        for k in ks:
            out.append({"k": k, "id": q["id"], "precision": float(np.mean(flags[:k])) if flags[:k] else 0.0,
                        "recall": float(len({h["title"] for h in hits[:k]} & gold) / len(gold))})
    return out


def mentioned_titles(question: str, titles: list[str]) -> list[str]:
    """Catalog titles written in the question (case-insensitive, whole words)."""
    ql = " " + " ".join(T.words(question)) + " "
    found = []
    for t in titles:
        tw = " ".join(T.words(t))
        if len(tw) >= 4 and f" {tw} " in ql:
            found.append(t)
    # keep the longest matches only ("Bumi Manusia" beats "Bumi")
    return [t for t in found if not any(t != o and " ".join(T.words(t)) in " ".join(T.words(o)) for o in found)]


_ASKED = re.compile(r"\b(?:novel|buku|komik|manga|karya|book|novella)\s+"
                    r"([A-Z0-9][\w'’.-]*(?:\s+(?:[A-Z0-9][\w'’.-]*|(?:der|de|van|von)\b))*)")


def _authors() -> list[str]:
    import kb
    return [a for b in kb.book_meta().values() for a in re.split(r";\s*", b["pengarang"])]


def asked_titles(question: str, titles: list[str]) -> tuple[list[str], list[str]]:
    """(titles in the catalog that the question names, capitalized titles it names that are NOT in the catalog).
    "Siapa pengarang novel Laut Bercerita?" -> ([], ["Laut Bercerita"])."""
    known = mentioned_titles(question, titles)
    unknown = []
    for m in _ASKED.finditer(question):
        name = m.group(1).strip(" ?.!,")
        nw = " ".join(T.words(name))
        if nw and not any(nw in " ".join(T.words(t)) or " ".join(T.words(t)) in nw for t in [*titles, *_authors()]):
            unknown.append(name)
    return known, unknown
