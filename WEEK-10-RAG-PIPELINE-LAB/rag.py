"""
rag.py: the RAG pipeline on the Bookshelf collection, plus RAPTOR and FLARE.

  Indexing (offline)      documents -> chunks -> embeddings -> vector store
  Retrieval (online)      query -> query embedding -> similarity search -> top-k context
  Generation (online)     prompt = template.format(context, question) -> LLM -> answer

  score(q, d)    = cosine(Encode(q), Encode(d))
  P(d | q)       = softmax over the top-k of score(q, d) / τ
  P(a | q)       = Σ_{d ∈ top-k} P(a | q, d) · P(d | q)            (the lecture's RAG scoring)

This module does not depend on Streamlit.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass

import numpy as np
from sklearn.decomposition import PCA
from sklearn.mixture import GaussianMixture

import chunking as C
import embeddings as E
import kb
import llm as L
from vectorstore import VectorStore


# ---------------------------------------------------------------------------
# Indexing
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class IndexSettings:
    strategy: str = "recursive"
    size: int = 800
    overlap: int = 100
    catalog: bool = True
    plots: bool = True
    fulltexts: tuple = ("alices-adventures-in-wonderland", "the-time-machine",
                        "the-strange-case-of-dr-jekyll-and-mr-hyde", "azab-dan-sengsara", "memutuskan-pertalian")
    chunk_cards: bool = False        # catalog cards are short: by default each card is one chunk
    sentence_level: bool = False     # recursive: add ". " between line and word
    percentile: float = 90.0         # semantic chunking threshold


def chunk_docs(docs: list[kb.Doc], s: IndexSettings, encoder: E.Encoder | None = None) -> list[dict]:
    out = []
    for d in docs:
        if d.kind == "catalog" and not s.chunk_cards:
            pieces = [C.Chunk(d.text, 0, len(d.text))]
        elif s.strategy == "recursive":
            pieces = C.recursive(d.text, s.size, s.overlap,
                                 C.SENTENCE_SEPARATORS if s.sentence_level else C.DEFAULT_SEPARATORS)
        elif s.strategy == "semantic":
            pieces = C.semantic(d.text, lambda t: E.standalone(encoder, t), s.percentile, max_size=s.size)[0]
        else:
            pieces = C.split(d.text, s.strategy, s.size, s.overlap)
        for j, p in enumerate(pieces):
            out.append({"id": f"{d.doc_id}#{j:04d}", "doc_id": d.doc_id, "title": d.title, "kind": d.kind,
                        "kind_label": kb.KIND_LABEL[d.kind], "lang": d.lang, "text": p.text,
                        "start": p.start, "end": p.end, "n": j, "of": len(pieces)})
    return out


def build_store(s: IndexSettings, encoder: E.Encoder) -> tuple[VectorStore, list[dict]]:
    docs = kb.load(s.catalog, s.plots, list(s.fulltexts))
    chunks = chunk_docs(docs, s, encoder)
    store = VectorStore("bookshelf", encoder)
    store.add(ids=[c["id"] for c in chunks], documents=[c["text"] for c in chunks],
              metadatas=[{k: c[k] for k in ("title", "kind", "lang", "doc_id")} for c in chunks])
    return store, chunks


# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------
def retrieve(store: VectorStore, chunks: list[dict], query: str, k: int = 5, where: dict | None = None,
             tau: float = 0.05) -> list[dict]:
    res = store.query(query_texts=[query], n_results=k, where=where)
    hits = []
    for rank, (row, dist) in enumerate(zip(res["rows"][0], res["distances"][0]), 1):
        hits.append({**chunks[row], "rank": rank, "row": row, "score": 1 - dist, "distance": dist})
    if hits:
        p = L.softmax(np.array([h["score"] for h in hits]), tau)
        for h, pi in zip(hits, p):
            h["p_doc"] = float(pi)
    return hits


def rank_of(store: VectorStore, chunks: list[dict], query: str, gold: set[str], depth: int = 20) -> int | None:
    """1-based rank of the first chunk from a gold book, or None if not in the top `depth`."""
    res = store.query(query_texts=[query], n_results=depth)
    for r, row in enumerate(res["rows"][0], 1):
        if chunks[row]["title"] in gold:
            return r
    return None


def evaluate(store: VectorStore, chunks: list[dict], queries: list[dict], depth: int = 20) -> dict:
    """queries: [{"query": ..., "book": ...}] or [{"question": ..., "books": [...]}]."""
    ranks = []
    for q in queries:
        text = q.get("query") or q["question"]
        gold = {q["book"]} if "book" in q else set(q["books"])
        ranks.append(rank_of(store, chunks, text, gold, depth))
    def hit(k):
        return float(np.mean([r is not None and r <= k for r in ranks])) if ranks else 0.0
    mrr = float(np.mean([1 / r if r else 0 for r in ranks])) if ranks else 0.0
    return {"Hit@1": hit(1), "Hit@3": hit(3), "Hit@5": hit(5), "Hit@10": hit(10), "MRR": mrr, "ranks": ranks}


# ---------------------------------------------------------------------------
# RAG scoring: P(a|q) = Σ_d P(a|q,d) · P(d|q), with sentence-level answers
# ---------------------------------------------------------------------------
def _norm_sentence(s: str) -> str:
    return re.sub(r"\W+", " ", s.lower()).strip()


def marginalize(question: str, hits: list[dict], encoder: E.Encoder, tau_doc: float = 0.05,
                tau_ans: float = 0.05, top: int = 8) -> dict:
    """Candidate answers are the sentences of the retrieved chunks.

    P(d|q)   = softmax(score(q, d) / τ_doc) over the top-k chunks
    P(a|q,d) = softmax(cos(q, a) / τ_ans) over the sentences of chunk d (0 if a is not in d)
    P(a|q)   = Σ_d P(a|q,d) · P(d|q)
    A sentence that appears in two overlapping chunks gets probability from both."""
    p_doc = L.softmax(np.array([h["score"] for h in hits]), tau_doc)
    q = encoder.queries([question])[0]
    per_doc, keys, text_of = [], [], {}
    for h in hits:
        sents = [s for s in L._sentences(h["text"], h["title"]) if len(s) > 15]
        if not sents:
            per_doc.append({})
            continue
        cos = encoder.passages(sents) @ q
        p = L.softmax(cos, tau_ans)
        d = defaultdict(float)
        for s, pi, c in zip(sents, p, cos):
            key = _norm_sentence(s)
            d[key] += float(pi)
            text_of.setdefault(key, (s, float(c)))
        per_doc.append(d)
        keys += list(d)
    total = defaultdict(float)
    for d, pd in zip(per_doc, p_doc):
        for key, pa in d.items():
            total[key] += pa * pd
    ranked = sorted(total.items(), key=lambda kv: -kv[1])[:top]
    rows = []
    for key, p in ranked:
        row = {"answer (sentence)": text_of[key][0], "cos(q, a)": text_of[key][1], "P(a|q)": p}
        for i, (d, pd) in enumerate(zip(per_doc, p_doc), 1):
            row[f"[{i}]"] = d.get(key, 0.0) * pd
        rows.append(row)
    return {"p_doc": p_doc, "rows": rows, "in_docs": [sum(1 for d in per_doc if key in d) for key, _ in ranked]}


# ---------------------------------------------------------------------------
# RAPTOR: cluster -> summarize -> build tree -> retrieve from all levels
# ---------------------------------------------------------------------------
def extractive_summary(texts: list[str], titles: list[str], encoder: E.Encoder, n: int = 3) -> str:
    sents = [s for t in texts for s in L._sentences(t) if len(s) > 25]
    uniq = list(dict.fromkeys(titles))
    head = "Kelompok berisi " + ", ".join(uniq[:8]) + (f" dan {len(uniq) - 8} judul lain" if len(uniq) > 8 else "") + "."
    if not sents:
        return head
    S = E.standalone(encoder, sents)
    c = S.mean(axis=0)
    best = np.argsort(-(S @ c))[:n]
    return head + " " + " ".join(sents[i] for i in sorted(best))


SUMMARY_PROMPT = """Ringkas potongan-potongan teks dari koleksi buku berikut menjadi 3-4 kalimat bahasa Indonesia.
Sebutkan judul buku yang dibahas dan tema atau kejadian utama yang sama di antara mereka.

{texts}

Ringkasan:"""


def raptor_tree(nodes: list[dict], encoder: E.Encoder, emb: np.ndarray, summarize, max_levels: int = 3,
                max_clusters: int = 10, threshold: float = 0.1, seed: int = 0) -> tuple[list[dict], np.ndarray]:
    """nodes: level-0 leaves with "text" and "title". Returns all nodes (with "level", "children") and
    their embeddings. Soft clustering as in RAPTOR: a node joins every cluster whose Gaussian Mixture
    probability is above `threshold`. The dimension is reduced to 5 with PCA (the paper uses UMAP to 10) and the
    Gaussians have diagonal covariances: with a few dozen leaves, full covariances make BIC prefer 2 clusters."""
    all_nodes = [{**n, "level": 0, "children": [], "node_id": f"L0-{i}"} for i, n in enumerate(nodes)]
    all_emb = [emb]
    current = list(range(len(all_nodes)))
    for level in range(1, max_levels + 1):
        X = np.vstack(all_emb)[current]
        if len(current) <= 3:
            break
        Z = PCA(n_components=min(5, len(current) - 2, X.shape[1]), random_state=seed).fit_transform(X)
        best, best_bic = None, np.inf
        for k in range(2, min(max_clusters, len(current) // 2) + 1):
            gm = GaussianMixture(k, covariance_type="diag", random_state=seed, reg_covar=1e-4).fit(Z)
            bic = gm.bic(Z)
            if bic < best_bic:
                best, best_bic = gm, bic
        if best is None:
            break
        P = best.predict_proba(Z)
        groups = [[current[i] for i in np.where(P[:, c] > threshold)[0]] for c in range(P.shape[1])]
        groups = [g for g in groups if g]
        if len(groups) <= 1:
            break
        new = []
        for c, g in enumerate(groups):
            texts = [all_nodes[i]["text"] for i in g]
            titles = [t for i in g for t in all_nodes[i].get("titles", [all_nodes[i]["title"]])]
            summary = summarize(texts, titles)
            new.append({"text": summary, "title": f"Ringkasan level {level} · kelompok {c + 1}",
                        "titles": list(dict.fromkeys(titles)), "level": level, "children": g,
                        "node_id": f"L{level}-{c}", "kind": "summary", "kind_label": f"RAPTOR summary L{level}"})
        start = len(all_nodes)
        all_nodes += new
        all_emb.append(encoder.passages([n["text"] for n in new]))
        current = list(range(start, len(all_nodes)))
    return all_nodes, np.vstack(all_emb)


def raptor_search(query: str, encoder: E.Encoder, nodes: list[dict], emb: np.ndarray, k: int = 5,
                  collapsed: bool = True) -> list[tuple[int, float]]:
    q = encoder.queries([query])[0]
    sims = emb @ q
    if not collapsed:
        sims = np.where(np.array([n["level"] == 0 for n in nodes]), sims, -np.inf)
    top = np.argsort(-sims)[:k]
    return [(int(i), float(sims[i])) for i in top]


# ---------------------------------------------------------------------------
# FLARE: generate a sentence -> low confidence? -> retrieve with it -> regenerate
# ---------------------------------------------------------------------------
FLARE_PROMPT = """Anda adalah pustakawan untuk koleksi buku Bookshelf. Jawab pertanyaan berdasarkan konteks.
Tulis HANYA SATU kalimat berikutnya dari jawaban (lanjutkan jawaban yang sudah ada, jangan ulangi).
Jika jawaban sudah lengkap, tulis tepat: SELESAI

Konteks:
{context}

Pertanyaan: {question}
Jawaban sejauh ini: {answer}
Kalimat berikutnya:"""


def _first_sentence(text: str) -> str:
    text = text.strip().strip('"').strip()
    m = re.search(r"(.+?[.!?])(\s|$)", text, flags=re.S)
    return (m.group(1) if m else text).strip()


def _sentence_confidence(reply: L.Reply, sentence: str, support) -> tuple[float, list[tuple[str, float]], str]:
    """Token probabilities when the API returns logprobs (FLARE's method); otherwise the sentence's support
    in the retrieved context (highest cosine similarity to a context sentence) as a stand-in."""
    if reply.tokens:
        probs = L.token_probs(reply.tokens)
        acc, used = "", []
        for t, p in probs:
            if len(acc.strip()) >= len(sentence):
                break
            acc += t
            used.append((t, p))
        used = used or probs
        return min(p for _, p in used), used, "token probability"
    return float(support(sentence)), [], "support in context (no logprobs from the API)"


def flare(cfg: L.LLMConfig, store: VectorStore, chunks: list[dict], question: str, encoder: E.Encoder,
          k: int = 3, theta: float = 0.5, max_sentences: int = 4) -> dict:
    hits = retrieve(store, chunks, question, k)
    answer, steps = "", []

    def support_of(hs):
        sents = [s for h in hs for s in L._sentences(h["text"]) if len(s) > 10]
        S = encoder.passages(sents) if sents else np.zeros((0, 1))
        return lambda s: float((S @ encoder.queries([s])[0]).max()) if len(sents) else 0.0

    for i in range(max_sentences):
        prompt = FLARE_PROMPT.format(context=L.format_context(hits, 900), question=question, answer=answer or "-")
        r = L.complete(cfg, prompt, 0.0, 200, logprobs=True)
        draft = _first_sentence(r.text)
        if not draft or draft.upper().startswith("SELESAI"):
            steps.append({"step": i + 1, "draft": "SELESAI", "confidence": None, "retrieved": False})
            break
        conf, toks, how = _sentence_confidence(r, draft, support_of(hits))
        step = {"step": i + 1, "draft": draft, "confidence": conf, "how": how, "tokens": toks, "retrieved": False,
                "query": None, "final": draft, "context": [h["title"] for h in hits]}
        if conf < theta:
            low = {t.strip() for t, p in toks if p < theta and t.strip()}
            masked = " ".join(w for w in re.findall(r"\S+", draft) if w.strip(".,") not in low) if low else draft
            q2 = (question + " " + masked).strip()
            new_hits = retrieve(store, chunks, q2, k)
            hits = new_hits
            r2 = L.complete(cfg, FLARE_PROMPT.format(context=L.format_context(hits, 900), question=question,
                                                     answer=answer or "-"), 0.0, 200)
            step.update(retrieved=True, query=q2, final=_first_sentence(r2.text) or draft,
                        context=[h["title"] for h in hits])
            if step["final"].upper().startswith("SELESAI"):
                step["final"] = draft
        steps.append(step)
        answer = (answer + " " + step["final"]).strip()
    return {"answer": answer, "steps": steps}
