"""
app.py: Streamlit interface for RAG Pipeline Lab.

Run locally:
    streamlit run app.py
"""

from __future__ import annotations

import html
import time
import warnings
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
from sklearn.decomposition import PCA

import chunking as C
import embeddings as E
import kb
import llm as L
import rag

warnings.filterwarnings("ignore")
st.set_page_config(page_title="RAG Pipeline Lab", page_icon="📚", layout="wide")

ACCENT = "#0b7285"
PALETTE = ["#0b7285", "#e8a028", "#cf3a3f", "#5f3dc4", "#2b8a3e", "#c2255c", "#1971c2", "#8f6b00", "#495057",
           "#0ca678", "#d9480f", "#7048e8"]

st.markdown(
    """
<style>
.formula{font-family:"Courier New",monospace;font-size:14px;padding:6px 10px;border-radius:4px;
  background:rgba(128,140,160,.10);display:inline-block;margin:4px 0;white-space:pre-wrap}
.callout{border-left:3px solid rgba(232,160,40,.9);padding:6px 12px;margin:6px 0 10px;font-size:14.5px;
  background:rgba(232,160,40,.07)}
.pipe{display:flex;gap:4px;align-items:stretch;margin:4px 0 12px;flex-wrap:wrap}
.stage{flex:1 1 120px;min-width:0;border:1px solid rgba(128,140,160,.4);border-top:3px solid rgba(11,114,133,.85);
  border-radius:4px;padding:5px 8px;font-size:12.5px;line-height:1.35}
.stage.gen{border-top-color:rgba(207,58,63,.85)}
.stage.off{border-top-color:rgba(95,61,196,.85)}
.stage b{display:block;font-size:13.5px}
.arrow{align-self:center;opacity:.55}
.chunk{border:1px solid rgba(128,140,160,.35);border-radius:4px;padding:6px 10px;margin-bottom:6px;font-size:13.5px;
  line-height:1.45;white-space:pre-wrap}
.chunk .ov{background:rgba(232,160,40,.30);border-radius:2px}
.chunk .hd{font-size:12px;opacity:.7;display:block;margin-bottom:2px;white-space:normal}
.answer{border-left:3px solid rgba(11,114,133,.85);padding:8px 12px;background:rgba(11,114,133,.06);
  font-size:15px;line-height:1.5;margin:4px 0 8px;white-space:pre-wrap}
.answer.norag{border-left-color:rgba(207,58,63,.85);background:rgba(207,58,63,.05)}
.tok{border-radius:3px;padding:0 1px}
</style>
""",
    unsafe_allow_html=True,
)


def show(s: str) -> None:
    st.markdown(s, unsafe_allow_html=True)


def esc(s) -> str:
    return html.escape(str(s))


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def heat(df: pd.DataFrame, cols: list[str], digits: int = 3, extra: dict | None = None):
    def shade(col: pd.Series):
        v = col.astype(float)
        lo, hi = np.nanmin(v), np.nanmax(v)
        return [f"background-color: rgba(11,114,133,{0.06 + 0.44 * ((x - lo) / (hi - lo) if hi > lo else 0):.2f})"
                if pd.notna(x) else "" for x in v]
    return df.style.format({**{c: f"{{:.{digits}f}}" for c in cols}, **(extra or {})}, na_rep="—").apply(
        shade, subset=cols)


def pipeline_strip(stages: list[tuple[str, str, str]]):
    parts = []
    for i, (name, detail, cls) in enumerate(stages):
        if i:
            parts.append('<div class="arrow">→</div>')
        parts.append(f'<div class="stage {cls}"><b>{esc(name)}</b>{detail}</div>')
    show('<div class="pipe">' + "".join(parts) + "</div>")


# ---------------------------------------------------------------------------
# Cached work
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner="Loading the embedding model…")
def get_model(choice: str):
    return E.load(choice)


def encoder_for(choice: str) -> tuple[E.Encoder, str | None]:
    enc, err = get_model(choice)
    if not enc.real:                       # LSA is fitted per knowledge base: never share a fitted one
        enc = E.Encoder(E.LSA, False)
    return enc, err


@st.cache_resource(show_spinner="Chunking and embedding the knowledge base…", max_entries=6)
def get_index(settings: rag.IndexSettings, choice: str):
    enc, err = encoder_for(choice)
    t = time.perf_counter()
    store, chunks = rag.build_store(settings, enc)
    return store, chunks, enc, err, time.perf_counter() - t


@st.cache_data(show_spinner=False)
def all_docs() -> list[kb.Doc]:
    return kb.load(True, True, [i["slug"] for i in kb.fulltext_index()])


@st.cache_data(show_spinner=False)
def qa_set() -> list[dict]:
    return kb.load_qa()


@st.cache_data(show_spinner=False)
def test_queries() -> dict:
    return kb.load_retrieval_queries()


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
FT = kb.fulltext_index()
FT_TITLE = {i["slug"]: f"{i['title']} ({i['lang']}, {i['chars'] // 1000}k chars)" for i in FT}
DEFAULT_FT = list(rag.IndexSettings().fulltexts)

with st.sidebar:
    st.header("📚 Knowledge base")
    use_cat = st.checkbox("Catalog cards (58 books)", True)
    use_plot = st.checkbox("Plot summaries (15 foreign books)", True)
    fts = st.multiselect("Full texts (public domain)", list(FT_TITLE), DEFAULT_FT, format_func=FT_TITLE.get)
    st.subheader("Chunking")
    strategy = st.selectbox("Strategy", list(C.STRATEGIES), format_func=C.STRATEGIES.get)
    unit = "tokens" if strategy == "fixed_tokens" else "characters"
    if strategy == "fixed_tokens":
        size = st.slider("Chunk size (tokens = words)", 40, 400, 150, 10)
        overlap = st.slider("Overlap (tokens)", 0, size // 2, 20, 5)
    elif strategy == "sentences":
        size = st.slider("Chunk size (characters)", 200, 2000, 800, 50)
        overlap = st.slider("Overlap (sentences)", 0, 3, 1)
    else:
        size = st.slider("Chunk size (characters)", 200, 2000, 800, 50)
        overlap = st.slider("Overlap (characters)", 0, size // 2, 100, 10,
                            disabled=strategy == "semantic",
                            help="10–20% of the chunk size is typical. Semantic chunking has no overlap.")
    sentence_level = strategy == "recursive" and st.checkbox(
        "Add a sentence level (\". \")", False, help="LangChain's default separators are paragraph, line, word, "
                                                    "character. This adds sentence between line and word.")
    percentile = st.slider("Breakpoint percentile", 50, 99, 90, 1) if strategy == "semantic" else 90
    chunk_cards = st.checkbox("Chunk catalog cards too", False,
                              help="Cards are 400–700 characters, so by default each card is one chunk.")
    st.subheader("Embedding")
    model_choice = st.selectbox("Model", E.CHOICES, help="multilingual-e5-small handles Indonesian and English.")

    st.header("✍️ Generation")
    secrets = {}
    try:
        secrets = dict(st.secrets.get("llm", {}))
    except Exception:
        secrets = {}
    provider = st.selectbox("LLM provider", list(L.PROVIDERS),
                            index=list(L.PROVIDERS).index(secrets.get("provider", "Groq"))
                            if secrets.get("provider") in L.PROVIDERS else 0)
    key_in = st.text_input("API key", type="password", placeholder="from secrets" if secrets.get("api_key") else
                           "paste a key, or leave empty", help="Used only for this session. Free keys: "
                           + ", ".join(f"{p}: {v['key_url']}" for p, v in L.PROVIDERS.items() if v["key_url"]))
    model_in = st.text_input("Model", secrets.get("model", "") if provider == secrets.get("provider", provider) else "",
                             placeholder=L.PROVIDERS[provider]["model"] or "model id")
    base_in = st.text_input("Base URL", secrets.get("base_url", ""), placeholder=L.PROVIDERS[provider]["base_url"]
                            or "https://…/v1") if provider == "OpenAI-compatible" else ""
    cfg = L.LLMConfig(provider, key_in or (secrets.get("api_key", "") if provider == secrets.get("provider", provider)
                                           else ""), model_in, base_in)
    if cfg.ready:
        st.success(f"LLM: {provider} · `{cfg.model_id}`")
    else:
        st.info("No API key: answers are **extractive** (best sentences from the context).")
    temperature = st.slider("Temperature", 0.0, 1.0, 0.0, 0.1, help="0 = deterministic, 1 = creative")
    top_k = st.slider("Top-k", 1, 10, 4, help="k = 3–10 is typical.")

settings = rag.IndexSettings(strategy, size, overlap, use_cat, use_plot, tuple(fts), chunk_cards, sentence_level,
                             float(percentile))
if not (use_cat or use_plot or fts):
    st.warning("Choose at least one source for the knowledge base.")
    st.stop()

store, chunks, enc, model_err, index_secs = get_index(settings, model_choice)
if model_err:
    st.warning(f"**{model_choice}** is not available ({model_err}). Using **LSA (offline)** embeddings instead: "
               "they match words, not meaning, so questions in one language rarely find text in another.")

with st.sidebar:
    st.caption(f"Index: **{store.count():,}** chunks · {enc.dim} dimensions · built in {index_secs:.1f} s")


def answer(question: str, hits: list[dict], temp: float | None = None) -> dict:
    temp = temperature if temp is None else temp
    if cfg.ready:
        prompt = L.build_prompt(question, hits)
        try:
            r = L.complete(cfg, prompt, temp, 700)
            return {"text": r.text, "mode": "llm", "prompt": prompt, "reply": r}
        except Exception as e:
            st.error(f"The LLM call failed ({e}). Showing the extractive answer instead.")
    ex = L.extractive_answer(question, hits, enc.queries, enc.passages, 2, temp)
    return {"text": ex["text"], "mode": "extractive", "prompt": L.build_prompt(question, hits), "table": ex["table"]}


QA = qa_set()
QA_BY_Q = {q["question"]: q for q in QA}
EXAMPLES = ["(type your own)"] + [q["question"] for q in QA]

st.title("📚 RAG Pipeline Lab")
st.caption("Retrieval-Augmented Generation on the Bookshelf collection: chunking, embeddings, a vector store, "
           "and an LLM that answers from what was retrieved. Session 10: RAG I, foundations and the standard pipeline.")

tabs = st.tabs(["1 · RAG pipeline", "2 · Chunking", "3 · Embeddings & vector store", "4 · RAG scoring",
                "5 · RAPTOR", "6 · FLARE", "7 · Evaluation", "8 · LangChain & Chroma"])

# ===========================================================================
# 1. RAG pipeline
# ===========================================================================
with tabs[0]:
    show('<div class="callout">LLMs <b>hallucinate</b>, stop at a <b>knowledge cutoff</b>, and cannot see '
         '<b>private data</b>. RAG (Lewis et al., NeurIPS 2020) retrieves passages from a knowledge base and puts '
         'them in the prompt, so the answer is <b>grounded</b> in the collection and the knowledge can be updated '
         'without retraining.</div>')
    pick = st.selectbox("Example question (from the test set)", EXAMPLES, index=1, key="ex1")
    q = st.text_input("Question", "" if pick == EXAMPLES[0] else pick, key="q1",
                      placeholder="e.g. Siapa pengarang novel Laskar Pelangi?")
    if q:
        t0 = time.perf_counter()
        hits = rag.retrieve(store, chunks, q, top_k)
        t_ret = time.perf_counter() - t0
        qv = enc.queries([q])[0]
        res = answer(q, hits)
        prompt = res["prompt"]
        st.caption("INDEXING PHASE (offline, once)")
        pipeline_strip([
            ("Documents", f"{len(set(c['doc_id'] for c in chunks))} sources", "off"),
            ("Chunking", f"{store.count():,} chunks", "off"),
            ("Embedding model", esc(enc.name), "off"),
            ("Vector store", f"{store.count():,} × {enc.dim} matrix", "off"),
        ])
        st.caption("RETRIEVAL & GENERATION PHASE (online, per question)")
        pipeline_strip([
            ("User query", esc(q[:40] + ("…" if len(q) > 40 else "")), ""),
            ("Query embedding", f"{enc.dim}-d vector", ""),
            ("Similarity search", f"cosine, {t_ret * 1000:.0f} ms", ""),
            ("Top-k context", f"k = {len(hits)} · {sum(len(h['text']) for h in hits):,} chars", ""),
            ("LLM generation" if res["mode"] == "llm" else "Extractive answer",
             esc(cfg.model_id) if res["mode"] == "llm" else "no API key", "gen"),
        ])
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**RAG answer**" + (" (extractive)" if res["mode"] == "extractive" else ""))
            show(f'<div class="answer">{esc(res["text"])}</div>')
            if res["mode"] == "llm":
                r = res["reply"]
                st.caption(f"{r.seconds:.1f} s · {r.usage.get('prompt_tokens', '?')} prompt tokens · "
                           f"{r.usage.get('completion_tokens', '?')} completion tokens" + (f" · {r.note}" if r.note else ""))
            gt = QA_BY_Q.get(q)
            if gt:
                st.caption(f"Ground truth: {gt['ground_truth']}")
        with c2:
            st.markdown("**Without retrieval** (the LLM alone)")
            if cfg.ready:
                if st.toggle("Ask the LLM without context", False, key="norag"):
                    try:
                        r0 = L.complete(cfg, L.NO_RAG_TEMPLATE.format(question=q), temperature, 400)
                        show(f'<div class="answer norag">{esc(r0.text)}</div>')
                        st.caption("Compare: no sources, nothing to check it against, and questions about the "
                                   "collection itself (what is in it, which edition) cannot be answered.")
                    except Exception as e:
                        st.error(str(e))
            else:
                st.caption("Needs an LLM API key (sidebar). Without retrieval, an LLM can only answer from what it "
                           "memorized in training, and may make up authors, years, or plots.")

        st.subheader("Top-k context")
        tbl = pd.DataFrame([{"rank": h["rank"], "book": h["title"], "source": h["kind_label"],
                             "chunk": f"{h['n'] + 1}/{h['of']}", "cosine": h["score"], "distance": h["distance"],
                             "P(d|q)": h["p_doc"]} for h in hits])
        st.dataframe(heat(tbl, ["cosine", "P(d|q)"], extra={"distance": "{:.3f}"}), hide_index=True, width="stretch")
        for h in hits:
            with st.expander(f"[{h['rank']}] {h['title']} · {h['kind_label']} · cosine {h['score']:.3f}"):
                st.text(h["text"])
        with st.expander("Query embedding"):
            st.markdown(f"`{esc(enc.query_prefix)}` + question → {enc.dim} numbers, normalized to length 1 "
                        f"(‖q‖ = {np.linalg.norm(qv):.3f}). First 12:")
            st.code(np.array2string(qv[:12], precision=3, separator=", "))
        with st.expander("The prompt sent to the LLM (augment step)"):
            st.code(prompt, language="text")
            st.caption(f"≈ {len(prompt) // 4:,} tokens (about 4 characters per token).")
        if res["mode"] == "extractive":
            with st.expander("How the extractive answer was chosen"):
                st.markdown("score = cosine(question, sentence) + 0.5 · (share of question words in the sentence)")
                st.dataframe(heat(pd.DataFrame(res["table"][:12]), ["cosine", "word overlap", "score"]),
                             hide_index=True, width="stretch")

# ===========================================================================
# 2. Chunking
# ===========================================================================
with tabs[1]:
    show('<div class="callout"><b>Chunking</b> cuts documents into pieces that can be embedded and retrieved. '
         'Small chunks are <b>precise but lose context</b>; large chunks keep <b>full context but are noisy</b> '
         '(and one vector has to stand for many ideas).</div>')
    docs = all_docs()
    doc_names = {d.doc_id: f"{d.title} · {kb.KIND_LABEL[d.kind]} ({len(d.text):,} chars)" for d in docs
                 if d.kind != "catalog"}
    default_doc = "fulltext-the-time-machine"
    did = st.selectbox("Document", list(doc_names), index=list(doc_names).index(default_doc),
                       format_func=doc_names.get)
    doc = next(d for d in docs if d.doc_id == did)
    excerpt_len = st.slider("Work on the first … characters", 2000, min(60000, len(doc.text)),
                            min(12000, len(doc.text)), 1000)
    text = doc.text[:excerpt_len]

    def chunks_for(strat: str) -> list[C.Chunk]:
        if strat == "semantic":
            return C.semantic(text, lambda t: E.standalone(enc, t), percentile, max_size=size if strategy == "semantic"
                              else 800)[0]
        s_size = size if strat == strategy else (150 if strat == "fixed_tokens" else 800)
        s_ov = overlap if strat == strategy else (20 if strat == "fixed_tokens" else 1 if strat == "sentences" else 100)
        if strat == "recursive":
            return C.recursive(text, s_size, s_ov, C.SENTENCE_SEPARATORS if sentence_level else C.DEFAULT_SEPARATORS)
        return C.split(text, strat, s_size, s_ov)

    rows = []
    with st.spinner("Chunking…"):
        results = {s: chunks_for(s) for s in C.STRATEGIES}
    for s, ch in results.items():
        st_ = C.stats(ch, len(text))
        rows.append({"strategy": C.STRATEGIES[s] + ("  ← sidebar" if s == strategy else ""), "chunks": st_["chunks"],
                     "mean length": st_["mean"], "min": st_["min"], "max": st_["max"],
                     "duplicated by overlap": st_["duplication"]})
    st.markdown(f"**All strategies on this excerpt.** The sidebar strategy uses the sidebar settings; the others "
                f"use 800 characters / 150 tokens with a 100-character / 20-token / 1-sentence overlap.")
    st.dataframe(pd.DataFrame(rows).style.format({"mean length": "{:.0f}", "duplicated by overlap": "{:.1%}"}),
                 hide_index=True, width="stretch")

    ch = results[strategy]
    c1, c2 = st.columns([3, 2])
    with c1:
        st.markdown(f"**{C.STRATEGIES[strategy]}**: the first chunks. "
                    "<span style='background:rgba(232,160,40,.30)'>Highlighted</span> text also appears in the "
                    "previous chunk (overlap).", unsafe_allow_html=True)
        prev_end = -1
        for i, c in enumerate(ch[:4]):
            ov = max(0, min(prev_end, c.end) - c.start) if prev_end > c.start else 0
            shown = c.text.replace("\n\n", "\n")
            ov = len(c.text[:ov].replace("\n\n", "\n"))
            body = (f'<span class="ov">{esc(shown[:ov])}</span>' if ov else "") + esc(shown[ov:])
            show(f'<div class="chunk"><span class="hd">chunk {i + 1} · characters {c.start:,}–{c.end:,} · '
                 f'{len(c.text)} chars{f" · {ov} overlap" if ov else ""}</span>{body}</div>')
            prev_end = c.end
    with c2:
        lens = pd.DataFrame({"length (characters)": [len(c.text) for c in ch]})
        st.altair_chart(alt.Chart(lens).mark_bar(color=ACCENT).encode(
            x=alt.X("length (characters):Q", bin=alt.Bin(maxbins=30)), y=alt.Y("count()", title="chunks")).properties(
            height=220, title="Chunk lengths"), width="stretch")
        if strategy == "semantic":
            _, trace = C.semantic(text, lambda t: E.standalone(enc, t), percentile, max_size=size)
            dd = pd.DataFrame({"sentence": np.arange(1, len(trace.distances) + 1), "distance": trace.distances})
            base = alt.Chart(dd).mark_line(color=ACCENT).encode(x="sentence:Q", y="distance:Q")
            rule = alt.Chart(pd.DataFrame({"t": [trace.threshold]})).mark_rule(color="#cf3a3f", strokeDash=[4, 3]
                                                                               ).encode(y="t:Q")
            st.altair_chart((base + rule).properties(height=220, title=f"Cosine distance to the next sentence "
                            f"(cut above the {percentile}th percentile = {trace.threshold:.3f})"), width="stretch")
            st.caption(f"{len(trace.spans)} sentences, {len(trace.breaks)} breakpoints. "
                       + ("Embeddings: " + enc.name if enc.real else "Embeddings: LSA fitted on this excerpt."))
        st.markdown("**The same in LangChain**")
        if strategy == "recursive":
            st.code(f"from langchain_text_splitters import RecursiveCharacterTextSplitter\n"
                    f"splitter = RecursiveCharacterTextSplitter(chunk_size={size}, chunk_overlap={overlap}"
                    + (', separators=["\\n\\n", "\\n", ". ", " ", ""]' if sentence_level else "") + ")\n"
                    "chunks = splitter.split_text(text)", language="python")
            st.caption("tests/test_chunking.py checks that this lab's splitter gives exactly the same chunks.")
        elif strategy == "fixed_chars":
            st.code(f"from langchain_text_splitters import CharacterTextSplitter\n"
                    f"# separator=\"\" cuts at any character\nsplitter = CharacterTextSplitter(separator=\"\", "
                    f"chunk_size={size}, chunk_overlap={overlap})", language="python")
        elif strategy == "fixed_tokens":
            st.code(f"from langchain_text_splitters import TokenTextSplitter\n"
                    f"splitter = TokenTextSplitter(chunk_size={size}, chunk_overlap={overlap})  # tiktoken tokens",
                    language="python")
        elif strategy == "semantic":
            st.code("from langchain_experimental.text_splitter import SemanticChunker\n"
                    f"splitter = SemanticChunker(embeddings, breakpoint_threshold_type=\"percentile\",\n"
                    f"                           breakpoint_threshold_amount={percentile})", language="python")
        else:
            st.code("from langchain_text_splitters import NLTKTextSplitter\n"
                    f"splitter = NLTKTextSplitter(chunk_size={size})", language="python")

# ===========================================================================
# 3. Embeddings & vector store
# ===========================================================================
with tabs[2]:
    show('<div class="callout">Each chunk becomes a vector. Chunks with similar meaning end up close together, '
         'and the vector store finds the chunks closest to the question: '
         '<span class="formula">score(q, d) = cosine(Encode(q), Encode(d))</span></div>')
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Chunks", f"{store.count():,}")
    m2.metric("Dimensions", enc.dim)
    m3.metric("Matrix size", f"{store.embeddings.nbytes / 1e6:.1f} MB")
    m4.metric("Indexing time", f"{index_secs:.1f} s")
    if enc.real and enc.query_prefix:
        st.caption(f"{enc.name} was trained with prefixes: questions are embedded as `{enc.query_prefix}…` and "
                   f"chunks as `{enc.passage_prefix}…`.")
    q3 = st.text_input("Query", "monster made from corpses", key="q3")
    if q3:
        qv = enc.queries([q3])[0]
        sims = store.embeddings @ qv
        top = np.argsort(-sims)[:top_k]
        rng = np.random.default_rng(0)
        sample = np.unique(np.concatenate([rng.choice(store.count(), min(1500, store.count()), replace=False), top]))
        pca = PCA(2, random_state=0).fit(store.embeddings[sample])
        xy = pca.transform(store.embeddings[sample])
        qxy = pca.transform(qv[None, :])[0]
        titles = [chunks[i]["title"] for i in sample]
        common = pd.Series([c["title"] for c in chunks]).value_counts().index[:10]
        df = pd.DataFrame({"x": xy[:, 0], "y": xy[:, 1], "book": [t if t in common else "other" for t in titles],
                           "title": titles, "text": [chunks[i]["text"][:100] for i in sample],
                           "top-k": ["yes" if i in set(top) else "no" for i in sample]})
        dom = [*common, "other"]
        rngc = [*PALETTE[:len(common)], "#c9ced6"]
        pts = alt.Chart(df).mark_circle(opacity=0.55).encode(
            x=alt.X("x:Q", axis=None), y=alt.Y("y:Q", axis=None),
            color=alt.Color("book:N", scale=alt.Scale(domain=dom, range=rngc),
                            legend=alt.Legend(orient="bottom", columns=3, labelLimit=220)),
            size=alt.condition("datum['top-k'] == 'yes'", alt.value(140), alt.value(18)),
            tooltip=["title", "text"])
        qpt = alt.Chart(pd.DataFrame({"x": [qxy[0]], "y": [qxy[1]], "label": ["query"]})).mark_point(
            shape="cross", size=300, color="#000", strokeWidth=3).encode(x=alt.X("x:Q", axis=None),
                                                                         y=alt.Y("y:Q", axis=None), tooltip=["label"])
        c1, c2 = st.columns([3, 2])
        with c1:
            st.altair_chart((pts + qpt).properties(height=440, title="Chunks on the first two principal components "
                            "(large dots = top-k, cross = query)"), width="stretch")
            st.caption(f"PCA keeps {pca.explained_variance_ratio_.sum():.0%} of the variance, so distances on the "
                       "map are only a rough picture of cosine distances in the full space.")
        with c2:
            best = np.argsort(-sims)[:10]
            bd = pd.DataFrame({"chunk": [f"{chunks[i]['title'][:28]} #{chunks[i]['n'] + 1}" for i in best],
                               "cosine": sims[best]})
            st.altair_chart(alt.Chart(bd).mark_bar(color=ACCENT).encode(
                x=alt.X("cosine:Q"), y=alt.Y("chunk:N", sort=None, title=None),
                tooltip=["chunk", alt.Tooltip("cosine:Q", format=".3f")]).properties(
                height=300, title="10 nearest chunks"), width="stretch")
            st.markdown("**Vector store query** (same interface as a ChromaDB collection)")
            res = store.query(query_texts=[q3], n_results=3)
            st.code("store.query(query_texts=[" + repr(q3) + "], n_results=3)\n→ ids       " + str(res["ids"][0])
                    + "\n  distances " + str([round(d, 3) for d in res["distances"][0]]), language="python")

    st.subheader("Compare embedding models")
    st.caption("Embeds the current knowledge base with each model and runs the retrieval test queries "
               "(book-level hits). Each model takes from a few seconds (LSA) to about a minute.")
    pick_models = st.multiselect("Models", E.CHOICES, [model_choice, E.LSA] if model_choice != E.LSA else [E.LSA])
    if st.button("Run comparison", key="cmp_models"):
        TQ = test_queries()
        out = []
        for m in pick_models:
            s_, ch_, e_, err_, secs_ = get_index(settings, m)
            if err_ and m != E.LSA:
                st.warning(f"{m}: {err_}")
                continue
            r1 = rag.evaluate(s_, ch_, TQ["story"])
            r2 = rag.evaluate(s_, ch_, TQ["scene"])
            r3 = rag.evaluate(s_, ch_, [x for x in QA if x["books"]])
            out.append({"model": m, "dims": e_.dim, "index s": secs_,
                        "story Hit@5": r1["Hit@5"], "story MRR": r1["MRR"],
                        "scene Hit@5": r2["Hit@5"], "scene MRR": r2["MRR"],
                        "QA Hit@5": r3["Hit@5"], "QA MRR": r3["MRR"]})
        if out:
            cols = [c for c in out[0] if c not in ("model", "dims", "index s")]
            st.dataframe(heat(pd.DataFrame(out), cols, extra={"index s": "{:.1f}"}), hide_index=True,
                         width="stretch")

# ===========================================================================
# 4. RAG scoring
# ===========================================================================
with tabs[3]:
    show('<div class="formula">P(answer | query) = Σ_{d ∈ Top-k} P(answer | query, d) × P(d | query)\n\n'
         'P(d | query)          = retrieval score, turned into a distribution: softmax(cosine / τ)\n'
         'P(answer | query, d)  = generation probability\n'
         'answer                = LLM(prompt = template.format(context = d, question = q))</div>')
    st.markdown("An LLM API does not return P(answer | q, d) for a whole answer, so this tab uses **sentences of the "
                "retrieved chunks as candidate answers**: P(a | q, d) = softmax over the sentences of chunk d of "
                "cosine(q, a) / τ. A sentence that appears in two overlapping chunks gets probability from both: "
                "that is the sum over d.")
    pick4 = st.selectbox("Question", EXAMPLES[1:], index=15, key="ex4")
    c1, c2 = st.columns(2)
    tau_d = c1.select_slider("τ for P(d|q)", [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0], 0.05)
    tau_a = c2.select_slider("τ for P(a|q,d)", [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0], 0.05)
    hits4 = rag.retrieve(store, chunks, pick4, top_k, tau=tau_d)
    mg = rag.marginalize(pick4, hits4, enc, tau_d, tau_a)
    pd_tbl = pd.DataFrame([{"d": f"[{i + 1}]", "book": h["title"], "source": h["kind_label"], "cosine": h["score"],
                            "P(d|q)": p} for i, (h, p) in enumerate(zip(hits4, mg["p_doc"]))])
    st.markdown("**Step 1: P(d | q)** over the top-k")
    st.dataframe(heat(pd_tbl, ["cosine", "P(d|q)"]), hide_index=True, width="stretch")
    st.markdown("**Step 2: P(a | q) = Σ_d P(a | q, d) · P(d | q)**. Columns [1]…[k] are each chunk's term of the sum.")
    mt = pd.DataFrame(mg["rows"])
    st.dataframe(heat(mt, [c for c in mt.columns if c not in ("answer (sentence)",)]), hide_index=True,
                 width="stretch")
    if pick4 in QA_BY_Q:
        st.caption(f"Ground truth: {QA_BY_Q[pick4]['ground_truth']}")
    st.markdown("τ = 1 with cosine scores gives an almost uniform distribution (cosines differ by a few hundredths); "
                "a small τ trusts the best-scoring chunk much more.")

    st.subheader("Temperature")
    st.markdown("An LLM picks each next token from softmax(logits / T). The same happens here with the candidate "
                "sentences: T → 0 always takes the best one (deterministic); T = 1 spreads the choice (creative).")
    if mg["rows"]:
        base_scores = np.sort(np.array([r["cos(q, a)"] for r in mg["rows"]]))[::-1]
        td = []
        for T in [0.02, 0.1, 0.5, 1.0]:
            for i, p in enumerate(L.softmax(base_scores, T)):
                td.append({"T": f"T = {T}", "candidate": f"#{i + 1}", "probability": p})
        st.altair_chart(alt.Chart(pd.DataFrame(td)).mark_bar(color=ACCENT).encode(
            x=alt.X("candidate:N", sort=None), y="probability:Q", column=alt.Column("T:N", title=None)).properties(
            width=150, height=160), width="content")

    st.subheader("Context window")
    ctx_tokens = len(L.build_prompt(pick4, hits4)) // 4
    cw = pd.DataFrame({"window": ["4K", "8K", "32K", "128K"], "tokens": [4096, 8192, 32768, 131072]})
    st.markdown(f"This prompt with k = {top_k} chunks is about **{ctx_tokens:,} tokens**. With {size}-character "
                f"chunks, a 4K-token window holds roughly **{max(1, (4096 - 300) * 4 // max(size, 1))} chunks**; "
                "a 128K window holds the whole of several novels, but more context is not always better "
                "(the next session's *context dilution*).")
    st.dataframe(cw.assign(**{"share used": ctx_tokens / cw["tokens"]}).style.format({"share used": "{:.1%}",
                                                                                       "tokens": "{:,}"}),
                 hide_index=True)

# ===========================================================================
# 5. RAPTOR
# ===========================================================================
with tabs[4]:
    show('<div class="callout"><b>RAPTOR</b> (Sarthi et al., ICLR 2024): cluster chunks → summarize each cluster → '
         'cluster the summaries again → a tree. Retrieval searches <b>all levels at once</b> ("collapsed tree"), '
         'so a broad question can match a summary while a detailed one still matches a leaf. Reported: +20% '
         'accuracy on QuALITY over flat RAG.</div>')
    src = st.radio("Leaves", ["Catalog cards (58 books)", "Chunks of one full text"], horizontal=True)
    if src.startswith("Catalog"):
        leaf_rows = [i for i, c in enumerate(chunks) if c["kind"] == "catalog"]
        if not leaf_rows:
            leaf_rows = None
    else:
        ft_titles = sorted({c["title"] for c in chunks if c["kind"] == "fulltext"})
        if ft_titles:
            bt = st.selectbox("Book", ft_titles, index=ft_titles.index("The Time Machine")
                              if "The Time Machine" in ft_titles else 0)
            leaf_rows = [i for i, c in enumerate(chunks) if c["kind"] == "fulltext" and c["title"] == bt]
        else:
            leaf_rows = None
    if not leaf_rows:
        st.info("Add catalog cards or a full text to the knowledge base (sidebar).")
    else:
        use_llm_sum = cfg.ready and st.checkbox("Summarize with the LLM", True,
                                                help="Otherwise: extractive summaries (the cluster's most central "
                                                     "sentences).")
        st.caption(f"{len(leaf_rows)} leaves. Clustering: PCA to 5 dimensions (the paper uses UMAP) + Gaussian Mixture, number of "
                   "clusters chosen by BIC, soft assignment (a leaf joins every cluster with probability > 0.1).")
        key = (settings, model_choice, tuple(leaf_rows), use_llm_sum, cfg.model_id)
        if st.button("Build the tree", key="raptor") or st.session_state.get("raptor_key") == key:
            if st.session_state.get("raptor_key") != key:
                def summarize(texts, titles):
                    if use_llm_sum:
                        joined = "\n\n".join(t[:700] for t in texts)[:7000]
                        try:
                            return L.complete(cfg, rag.SUMMARY_PROMPT.format(texts=joined), 0.0, 300).text
                        except Exception as e:
                            st.warning(f"LLM summary failed ({e}); using an extractive summary.")
                    return rag.extractive_summary(texts, titles, enc)
                with st.spinner("Clustering and summarizing…"):
                    nodes, emb = rag.raptor_tree([chunks[i] for i in leaf_rows], enc, store.embeddings[leaf_rows],
                                                 summarize)
                st.session_state.update(raptor_key=key, raptor_tree=(nodes, emb))
            nodes, emb = st.session_state["raptor_tree"]
            lv = pd.Series([n["level"] for n in nodes]).value_counts().sort_index()
            st.markdown(" · ".join(f"**level {i}**: {n} {'leaves' if i == 0 else 'summaries'}" for i, n in lv.items()))
            for lvl in sorted(lv.index[1:], reverse=True):
                st.markdown(f"**Level {lvl}**")
                for n in [n for n in nodes if n["level"] == lvl]:
                    kids = [nodes[c] for c in n["children"]]
                    with st.expander(f"{n['node_id']} · {len(kids)} children · " + ", ".join(n["titles"][:4])
                                     + ("…" if len(n["titles"]) > 4 else "")):
                        st.write(n["text"])
                        st.caption("Children: " + "; ".join((k["node_id"] + " " + k["title"])[:60] for k in kids[:20]))
            qr = st.text_input("Query", "Tema apa yang sering muncul pada novel-novel lama terbitan Balai Pustaka?"
                               if src.startswith("Catalog") else "What happens to the Eloi at night?", key="qr")
            if qr:
                c1, c2 = st.columns(2)
                for col, collapsed, name in [(c1, False, "Flat RAG (leaves only)"),
                                             (c2, True, "RAPTOR collapsed tree (all levels)")]:
                    with col:
                        st.markdown(f"**{name}**")
                        rr = rag.raptor_search(qr, enc, nodes, emb, top_k, collapsed)
                        st.dataframe(pd.DataFrame([{"node": nodes[i]["node_id"], "level": nodes[i]["level"],
                                                    "title": nodes[i]["title"][:50], "cosine": s}
                                                   for i, s in rr]).style.format({"cosine": "{:.3f}"}),
                                     hide_index=True, width="stretch")

# ===========================================================================
# 6. FLARE
# ===========================================================================
with tabs[5]:
    show('<div class="callout"><b>FLARE</b> (Jiang et al., EMNLP 2023), Forward-Looking Active REtrieval: the LLM '
         'writes the answer one sentence at a time. If a draft sentence contains <b>low-confidence tokens</b>, '
         'it is used (with those tokens masked out) as a new query, and the sentence is regenerated with the new '
         'context. Retrieval happens when the model needs it, not only once at the start.</div>')
    show('<div class="formula">for each next sentence ŝ:\n'
         '    ŝ = LLM(question, context, answer so far)          # look ahead\n'
         '    if min token probability in ŝ < θ:\n'
         '        context = retrieve(question + ŝ without the unsure tokens)\n'
         '        ŝ = LLM(question, new context, answer so far)  # regenerate\n'
         '    answer += ŝ</div>')
    if not cfg.ready:
        st.info("FLARE needs an LLM: it reads the model's own confidence while it writes. Add an API key in the "
                "sidebar to run it.")
    else:
        pick6 = st.selectbox("Question", EXAMPLES[1:], index=19, key="ex6")
        theta = st.slider("θ (confidence threshold)", 0.1, 0.95, 0.5, 0.05)
        if st.button("Run FLARE", key="flare"):
            with st.spinner("Generating sentence by sentence…"):
                try:
                    fr = rag.flare(cfg, store, chunks, pick6, enc, min(top_k, 4), theta)
                except Exception as e:
                    st.error(str(e))
                    fr = None
            if fr:
                show(f'<div class="answer">{esc(fr["answer"])}</div>')
                if pick6 in QA_BY_Q:
                    st.caption(f"Ground truth: {QA_BY_Q[pick6]['ground_truth']}")
                for s in fr["steps"]:
                    if s["draft"] == "SELESAI":
                        st.caption(f"Step {s['step']}: the model says the answer is complete.")
                        continue
                    st.markdown(f"**Step {s['step']}** · confidence {s['confidence']:.2f} ({s['how']}) · "
                                + ("🔎 **retrieved again**" if s["retrieved"] else "kept"))
                    if s["tokens"]:
                        spans = "".join(
                            f'<span class="tok" style="background:rgba(207,58,63,{0.55 * (1 - p):.2f})">{esc(t)}</span>'
                            for t, p in s["tokens"])
                        show(f'<div class="chunk"><span class="hd">draft, shaded by uncertainty (1 − p)</span>'
                             f'{spans}</div>')
                    else:
                        show(f'<div class="chunk"><span class="hd">draft</span>{esc(s["draft"])}</div>')
                    if s["retrieved"]:
                        st.caption(f"New query: {s['query']}  →  context: {', '.join(dict.fromkeys(s['context']))}")
                        show(f'<div class="chunk"><span class="hd">regenerated</span>{esc(s["final"])}</div>')
                if not any(s.get("tokens") for s in fr["steps"]):
                    st.caption("This provider did not return token log-probabilities, so confidence is the draft's "
                               "support in the retrieved context (its highest cosine similarity to a context "
                               "sentence) instead of FLARE's token probability.")

# ===========================================================================
# 7. Evaluation
# ===========================================================================
with tabs[6]:
    st.markdown("Retrieval quality of the **current index** on three test sets. A hit is a retrieved chunk from the "
                "correct book. **Story**: 58 descriptions of a story, as typed by a reader who forgot the title "
                "(from the Bookshelf product). **Scene**: 21 scenes, characters, or objects that are *not* in the "
                "synopsis, so only a full text or a plot summary can match. **QA**: the 21 questions of the test "
                "set that have a source in the collection.")
    TQ = test_queries()
    sets = {"Story (58)": TQ["story"], "Scene (21)": TQ["scene"], "QA (21)": [x for x in QA if x["books"]]}
    res_rows, per = [], {}
    for name, qs in sets.items():
        r = rag.evaluate(store, chunks, qs)
        per[name] = r["ranks"]
        res_rows.append({"test set": name, **{k: v for k, v in r.items() if k != "ranks"}})
    st.dataframe(heat(pd.DataFrame(res_rows), ["Hit@1", "Hit@3", "Hit@5", "Hit@10", "MRR"]), hide_index=True,
                 width="stretch")
    which = st.selectbox("Per query", list(sets))
    st.dataframe(pd.DataFrame([{"query": q.get("query") or q["question"],
                                "correct book": q.get("book") or ", ".join(q["books"]),
                                "rank of first hit": str(r) if r else "> 20"} for q, r in zip(sets[which], per[which])]),
                 hide_index=True, width="stretch")

    st.subheader("Chunking experiment")
    st.caption("Rebuilds the index with each setting (same sources and model) and runs the Scene and QA sets, "
               "which depend on how the full texts are cut. Catalog cards stay whole.")
    grid = st.multiselect("Settings", ["recursive 300/50", "recursive 800/100", "recursive 1500/200",
                                       "fixed_chars 800/0", "fixed_chars 800/100", "sentences 800/1",
                                       "semantic 1500/0"],
                          ["recursive 300/50", "recursive 800/100", "recursive 1500/200", "fixed_chars 800/0"])
    if st.button("Run experiment", key="chunk_exp"):
        out = []
        for g in grid:
            sname, nums = g.split()
            sz, ov = map(int, nums.split("/"))
            s2 = rag.IndexSettings(sname, sz, ov, use_cat, use_plot, tuple(fts), chunk_cards, False, float(percentile))
            st2, ch2, e2, _, secs2 = get_index(s2, model_choice)
            a = rag.evaluate(st2, ch2, TQ["scene"])
            b = rag.evaluate(st2, ch2, sets["QA (21)"])
            out.append({"setting": g, "chunks": len(ch2), "index s": secs2, "Scene Hit@1": a["Hit@1"],
                        "Scene Hit@5": a["Hit@5"], "Scene MRR": a["MRR"], "QA Hit@1": b["Hit@1"],
                        "QA Hit@5": b["Hit@5"], "QA MRR": b["MRR"]})
        df = pd.DataFrame(out)
        st.dataframe(heat(df, [c for c in df.columns if "@" in c or "MRR" in c], extra={"index s": "{:.1f}"}),
                     hide_index=True, width="stretch")

# ===========================================================================
# 8. LangChain & Chroma
# ===========================================================================
with tabs[7]:
    st.markdown("The lecture builds the pipeline with **LangChain** and **ChromaDB**. "
                "[`langchain_chroma_rag.py`](langchain_chroma_rag.py) does the same on this collection with those "
                "libraries; this app writes each step out by hand so it can show what happens inside.")
    st.markdown("""
| Step | Lecture (LangChain + Chroma) | This lab |
|---|---|---|
| 1. Prepare documents | `documents = [...]` | `kb.load()`: catalog cards, plot summaries, full texts |
| 2. Chunking | `RecursiveCharacterTextSplitter(chunk_size, chunk_overlap)` | `chunking.recursive()`: same algorithm, same output |
| 3. Embedding | `HuggingFaceEmbeddings("all-MiniLM-L6-v2")` | `embeddings.load()`: same models through sentence-transformers |
| 3. Vector store | `Chroma.from_texts(chunks, embeddings)` | `VectorStore.add()`: same interface, exact search |
| 4. Retrieve | `vectorstore.similarity_search(query, k)` | `VectorStore.query()` / `rag.retrieve()` |
| 5. Generate | `llm.invoke(prompt.format(context, question))` | `llm.complete()` on an OpenAI-compatible API |
""")
    code = (Path(__file__).parent / "langchain_chroma_rag.py").read_text(encoding="utf-8")
    st.code(code, language="python")
