"""
app.py: Streamlit interface for Advanced RAG Lab.

Run locally:
    streamlit run app.py
"""

from __future__ import annotations

import html
import time
import warnings

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

import crag
import embeddings as E
import engine as EN
import graphrag as GR
import kb
import llm as L
import ragas_eval as RE
import retrieval as R
import selfrag

warnings.filterwarnings("ignore")
st.set_page_config(page_title="Advanced RAG Lab", page_icon="🛠️", layout="wide")

ACCENT = "#0b7285"
LABEL_COLOR = {"Correct": "#2b8a3e", "Ambiguous": "#e8a028", "Incorrect": "#cf3a3f", "Yes": "#2b8a3e", "No": "#cf3a3f",
               "Relevant": "#2b8a3e", "Irrelevant": "#cf3a3f"}

st.markdown(
    """
<style>
.formula{font-family:"Courier New",monospace;font-size:14px;padding:6px 10px;border-radius:4px;
  background:rgba(128,140,160,.10);display:inline-block;margin:4px 0;white-space:pre-wrap}
.callout{border-left:3px solid rgba(232,160,40,.9);padding:6px 12px;margin:6px 0 10px;font-size:14.5px;
  background:rgba(232,160,40,.07)}
.answer{border-left:3px solid rgba(11,114,133,.85);padding:8px 12px;background:rgba(11,114,133,.06);
  font-size:15px;line-height:1.5;margin:4px 0 8px;white-space:pre-wrap}
.answer.bad{border-left-color:rgba(207,58,63,.85);background:rgba(207,58,63,.05)}
.badge{display:inline-block;border-radius:3px;padding:1px 7px;color:#fff;font-size:12.5px;font-weight:600;margin-right:4px}
.chunk{border:1px solid rgba(128,140,160,.35);border-radius:4px;padding:6px 10px;margin-bottom:6px;font-size:13.5px;
  line-height:1.45;white-space:pre-wrap}
.chunk .hd{font-size:12px;opacity:.7;display:block;margin-bottom:2px;white-space:normal}
.evo{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin:6px 0 12px}
.evo div{border:1px solid rgba(128,140,160,.4);border-radius:4px;padding:6px 9px;font-size:12.5px;line-height:1.35}
.evo b{display:block;font-size:14px}
</style>
""",
    unsafe_allow_html=True,
)


def show(s: str) -> None:
    st.markdown(s, unsafe_allow_html=True)


def esc(s) -> str:
    return html.escape(str(s))


def badge(label: str, text: str | None = None) -> str:
    return f'<span class="badge" style="background:{LABEL_COLOR.get(label, "#495057")}">{esc(text or label)}</span>'


def heat(df: pd.DataFrame, cols: list[str], digits: int = 3, extra: dict | None = None):
    def shade(col: pd.Series):
        v = pd.to_numeric(col, errors="coerce").astype(float)
        lo, hi = np.nanmin(v) if v.notna().any() else 0, np.nanmax(v) if v.notna().any() else 0
        return [f"background-color: rgba(11,114,133,{0.06 + 0.44 * ((x - lo) / (hi - lo) if hi > lo else 0):.2f})"
                if pd.notna(x) else "" for x in v]
    return df.style.format({**{c: f"{{:.{digits}f}}" for c in cols}, **(extra or {})}, na_rep="—").apply(
        shade, subset=cols)


def answer_box(text: str, bad: bool = False):
    show(f'<div class="answer{" bad" if bad else ""}">{esc(text)}</div>')


# ---------------------------------------------------------------------------
# Cached work
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner="Loading the embedding model…")
def get_model(choice: str):
    return E.load(choice)


@st.cache_resource(show_spinner="Chunking and embedding the knowledge base…", max_entries=4)
def get_index(settings: R.IndexSettings, choice: str):
    enc, err = get_model(choice)
    if not enc.real:
        enc = E.Encoder(E.LSA, False)
    t = time.perf_counter()
    store, chunks = R.build_store(settings, enc)
    return store, chunks, enc, err, time.perf_counter() - t


@st.cache_resource(show_spinner="Building the knowledge graph and its communities…", max_entries=4)
def get_graph(_eng: EN.Engine, use_llm: bool, resolution: float, llm_key: str) -> GR.Graph:
    return GR.build(_eng, use_llm, resolution)


@st.cache_resource(show_spinner=False, max_entries=4)
def get_threshold(settings: R.IndexSettings, choice: str) -> float:
    store, chunks, enc, _, _ = get_index(settings, choice)
    eng = EN.Engine(store, chunks, enc, L.LLMConfig())
    return selfrag.calibrate(eng, [q["query"] for q in kb.load_retrieval_queries()["story"]])


QA = kb.load_qa()
QA_BY_ID = {q["id"]: q for q in QA}
TITLES = list(kb.book_meta())
FT = kb.fulltext_index()
FT_TITLE = {i["slug"]: f"{i['title']} ({i['lang']})" for i in FT}


def qa_label(qid: str) -> str:
    q = QA_BY_ID[qid]
    return f"{qid} · {q['type']} · {q['question']}"


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("📚 Knowledge base")
    use_cat = st.checkbox("Catalog cards (58 books)", True)
    use_plot = st.checkbox("Plot summaries (15 foreign books)", True)
    fts = st.multiselect("Full texts (public domain)", list(FT_TITLE), list(R.IndexSettings().fulltexts),
                         format_func=FT_TITLE.get)
    size = st.slider("Chunk size (characters)", 300, 1500, 800, 50, help="Recursive splitting, as in Session 10.")
    overlap = st.slider("Overlap (characters)", 0, size // 2, 100, 10)
    model_choice = st.selectbox("Embedding model", E.CHOICES)
    top_k = st.slider("Top-k", 1, 10, 4)

    st.header("✍️ LLM")
    try:
        secrets = dict(st.secrets.get("llm", {}))
    except Exception:
        secrets = {}
    provider = st.selectbox("LLM provider", list(L.PROVIDERS),
                            index=list(L.PROVIDERS).index(secrets["provider"]) if secrets.get("provider") in L.PROVIDERS else 0)
    same = provider == secrets.get("provider", provider)
    key_in = st.text_input("API key", type="password", placeholder="from secrets" if secrets.get("api_key") else
                           "paste a key, or leave empty", help="Used only for this session. Free keys: "
                           + ", ".join(f"{p}: {v['key_url']}" for p, v in L.PROVIDERS.items() if v["key_url"]))
    model_in = st.text_input("Model", secrets.get("model", "") if same else "",
                             placeholder=L.PROVIDERS[provider]["model"] or "model id")
    base_in = st.text_input("Base URL", secrets.get("base_url", ""), placeholder=L.PROVIDERS[provider]["base_url"]
                            or "https://…/v1") if provider == "OpenAI-compatible" else ""
    cfg = L.LLMConfig(provider, key_in or (secrets.get("api_key", "") if same else ""), model_in, base_in)
    if cfg.ready:
        st.success(f"LLM: {provider} · `{cfg.model_id}`")
    else:
        st.info("No API key: critics, evaluators and answers use **offline heuristics** (word coverage, cosine) "
                "and **extractive** answers. Every step is still shown.")
    temperature = st.slider("Temperature", 0.0, 1.0, 0.0, 0.1)

if not (use_cat or use_plot or fts):
    st.warning("Choose at least one source for the knowledge base.")
    st.stop()
settings = R.IndexSettings("recursive", size, overlap, use_cat, use_plot, tuple(fts))
store, chunks, enc, model_err, index_secs = get_index(settings, model_choice)
if model_err:
    st.warning(f"**{model_choice}** is not available ({model_err}). Using **LSA (offline)** embeddings instead.")
with st.sidebar:
    st.caption(f"Index: **{store.count():,}** chunks · {enc.dim} dimensions · built in {index_secs:.1f} s")


def new_engine() -> EN.Engine:
    return EN.Engine(store, chunks, enc, cfg, top_k, temperature)


def run_safely(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except L.LLMError as e:
        st.error(f"LLM call failed: {e}")
    return None


def memo(key: tuple, fn, *a, **kw):
    """Run once per question and settings, then reuse: Streamlit reruns the whole page on every click, and
    LLM calls are slow and rate-limited."""
    cache = st.session_state.setdefault("memo", {})
    full = (key, settings, model_choice, cfg.provider, cfg.model_id, cfg.ready, temperature, top_k)
    if full not in cache:
        out = run_safely(fn, *a, **kw)
        if out is None:
            return None
        cache[full] = out
    return cache[full]


st.title("🛠️ Advanced RAG Lab")
st.caption("Self-RAG, CRAG, GraphRAG and RAGAS on the Bookshelf collection. "
           "Session 11: RAG II, beyond the standard pipeline.")
show('<div class="evo">'
     '<div><b>Standard RAG</b>Retrieve → Generate</div>'
     '<div><b>Self-RAG</b>Adaptive retrieval with reflection tokens</div>'
     '<div><b>CRAG</b>Corrective retrieval with confidence scoring</div>'
     '<div><b>GraphRAG</b>Knowledge graph + community summaries</div>'
     '<div><b>Modular RAG</b>LEGO-like patterns: linear, branching, loop</div>'
     '<div><b>Agentic RAG</b>An LLM agent plans multi-step retrieval (Session 12)</div></div>')

tabs = st.tabs(["1 · Limits of standard RAG", "2 · Self-RAG", "3 · CRAG", "4 · GraphRAG", "5 · RAGAS",
                "6 · Compare"])

# ===========================================================================
# 1. Limits
# ===========================================================================
with tabs[0]:
    st.markdown("Standard RAG runs the same two steps for every question: retrieve the top-k chunks, then generate. "
                "Each row below is a question from the test set that runs into one of the lecture's five problems.")
    PROBLEMS = [
        ("Always retrieve", "q24", "Every query triggers retrieval, even a general one. The retrieved chunks are "
         "about something else and only add noise (or mislead the LLM)."),
        ("No quality control", "q22", "Nothing checks whether the retrieved chunks are relevant. This book is not "
         "in the collection, but the top-k chunks are passed on anyway."),
        ("Single-hop only", "q11", "The answer needs two hops: book → its author → the author's other books. "
         "One similarity search finds the first book, not the second."),
        ("No self-correction", "q14", "A broad question about the whole collection. If the chunks miss, nothing "
         "notices it and tries again."),
        ("Context dilution", "q16", "More chunks are not better: as k grows, more of the context comes from other "
         "books (see the chart below)."),
    ]
    eng = new_engine()
    for name, qid, why in PROBLEMS:
        q = QA_BY_ID[qid]
        with st.expander(f"**{name}** · {q['question']}", expanded=name == "Always retrieve"):
            st.markdown(why)
            res = memo(("std", qid, name), EN.standard_rag, eng, q["question"], 10 if name == "Context dilution" else None)
            if res:
                gold = set(q["books"])
                st.dataframe(pd.DataFrame([{"rank": h["rank"], "book": h["title"], "source": h["kind_label"],
                                            "cosine": round(h["score"], 3),
                                            "from a correct book": ("✓" if h["title"] in gold else "✗") if gold else "—"}
                                           for h in res["hits"]]), hide_index=True, width="stretch")
                answer_box(res["answer"], bad=True)
                st.caption(f"Ground truth: {q['ground_truth']}")

    st.subheader("Context dilution")
    st.markdown("For the 21 test questions with a source in the collection: the share of the top-k chunks that come "
                "from a correct book (**precision**), and the share of correct books found (**recall**). Recall "
                "rises slowly while precision falls: the extra chunks are mostly noise for the LLM to ignore.")
    dil = pd.DataFrame(EN.context_precision_by_k(eng, [q for q in QA if q["books"]]))
    agg = dil.groupby("k")[["precision", "recall"]].mean().reset_index().melt("k", var_name="measure")
    st.altair_chart(alt.Chart(agg).mark_line(point=True).encode(
        x=alt.X("k:O", title="k (chunks in the context)"), y=alt.Y("value:Q", title=None, scale=alt.Scale(domain=[0, 1])),
        color=alt.Color("measure:N", scale=alt.Scale(range=[ACCENT, "#e8a028"]))).properties(height=260),
        width="stretch")

# ===========================================================================
# 2. Self-RAG
# ===========================================================================
with tabs[1]:
    show('<div class="callout"><b>Self-RAG</b> (Asai et al., ICLR 2024): the LLM learns <b>when</b> to retrieve '
         'and criticizes its own output with <b>reflection tokens</b>. Key insight: not every query needs '
         'retrieval.</div>')
    c1, c2 = st.columns([3, 2])
    with c1:
        show('<div class="formula">1. Generate [Retrieve]: P(Retrieve=Yes | q)\n'
             '2. IF Retrieve = Yes:\n'
             '   a. Retrieve top-k documents D = {d1, …, dk}\n'
             '   b. For each d_i: generate [IsRel] → P(IsRel | q, d_i)\n'
             '   c. Generate response y_i conditioned on relevant d_i\n'
             '   d. Generate [IsSup] → P(IsSup | q, d_i, y_i)\n'
             '   e. Generate [IsUse] → P(IsUse | q, y_i)\n'
             '3. Select best y_i based on combined reflection scores\n'
             '4. IF Retrieve = No: generate response directly</div>')
    with c2:
        st.markdown("""
| Token | Values |
|---|---|
| `[Retrieve]` | Yes / No |
| `[IsRel]` | Relevant / Irrelevant |
| `[IsSup]` | Fully / Partially supported / No support |
| `[IsUse]` | 5 / 4 / 3 / 2 / 1 |
""")
        st.caption("The real model was fine-tuned to write these tokens. Here an LLM is prompted as the critic, or, "
                   "without a key, heuristics decide: book words or titles in the question, top-1 similarity, and "
                   "word coverage.")
    calib = get_threshold(settings, model_choice)
    q_id = st.selectbox("Question", [q["id"] for q in QA], index=[q["id"] for q in QA].index("q24"),
                        format_func=qa_label, key="sr_q")
    q = QA_BY_ID[q_id]
    with st.expander("Settings"):
        a1, a2, a3, a4, a5 = st.columns(5)
        sim_th = a1.number_input("[Retrieve] cosine threshold", 0.0, 1.0, round(calib, 3), 0.01,
                                 help="Default: the 10th percentile of the top-1 cosine of 58 questions known to be "
                                      "about the collection, for the current embedding model.")
        rel_th = a2.number_input("[IsRel] threshold", 0.0, 1.0, 0.4, 0.05)
        w_rel = a3.number_input("w IsRel", 0.0, 2.0, 1.0, 0.1)
        w_sup = a4.number_input("w IsSup", 0.0, 2.0, 1.0, 0.1)
        w_use = a5.number_input("w IsUse", 0.0, 2.0, 0.5, 0.1)
    eng = new_engine()
    res = memo(("self", q_id, sim_th, rel_th, w_rel, w_sup, w_use), selfrag.run, eng, q["question"], TITLES, sim_th,
               rel_th, w_rel, w_sup, w_use)
    if res:
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Self-RAG** " + badge(res["decision"]["retrieve"], f"[Retrieve] = {res['decision']['retrieve']}"),
                        unsafe_allow_html=True)
            answer_box(res["answer"])
            st.caption(f"Ground truth: {q['ground_truth']} · {res['llm_calls']} LLM calls")
        with c2:
            std = memo(("std", q_id, None), EN.standard_rag, new_engine(), q["question"])
            if std:
                st.markdown("**Standard RAG** (always retrieves, no critique)")
                answer_box(std["answer"])
                st.caption("Retrieved: " + ", ".join(dict.fromkeys(h["title"] for h in std["hits"])))
        st.markdown("**Reflection tokens**")
        st.dataframe(pd.DataFrame(res["steps"]), hide_index=True, width="stretch")
        if res.get("candidates"):
            st.markdown("**Candidates** (one answer per relevant document)")
            cand = pd.DataFrame([{"y": f"y{i}", "document": c["doc"]["title"], "IsRel": c["rel"]["score"],
                                  "answer": c["answer"], "IsSup": c["issup"], "IsUse": c["isuse"],
                                  "combined": c["score"]} for i, c in enumerate(res["candidates"], 1)])
            st.dataframe(heat(cand, ["IsRel", "combined"], 2), hide_index=True, width="stretch")
            st.caption(f"combined = {w_rel}·IsRel + {w_sup}·IsSup (Fully 1, Partially 0.5, No 0) + "
                       f"{w_use}·(IsUse − 1)/4; the weights 1, 1, 0.5 are the paper's defaults.")
        st.caption(f"[Retrieve] threshold {sim_th:.3f}: the top-1 cosine of this question is "
                   f"{res['decision']['top_sim']:.3f}.")

# ===========================================================================
# 3. CRAG
# ===========================================================================
with tabs[2]:
    show('<div class="callout"><b>CRAG</b> (Yan et al., 2024) evaluates the retrieved documents <b>before</b> '
         'generation. A lightweight evaluator (in the paper: a fine-tuned T5-large) scores each document. '
         '<b>Correct</b> → refine and use; <b>Incorrect</b> → web search fallback; <b>Ambiguous</b> → combine both. '
         'Reported gain: 5–20% accuracy on several benchmarks.</div>')
    q_id = st.selectbox("Question", [q["id"] for q in QA], index=[q["id"] for q in QA].index("q22"),
                        format_func=qa_label, key="cr_q")
    q = QA_BY_ID[q_id]
    b1, b2, b3 = st.columns(3)
    upper = b1.slider("Upper threshold (Correct ≥)", 0.0, 1.0, 0.6, 0.05)
    lower = b2.slider("Lower threshold (Incorrect <)", 0.0, 1.0, 0.3, 0.05)
    use_web = b3.toggle("Web search (Wikipedia)", True,
                        help="id.wikipedia.org first, then en.wikipedia.org. No API key needed.")
    eng = new_engine()
    res = memo(("crag", q_id, upper, lower, use_web), crag.run, eng, q["question"], TITLES, upper, lower, use_web)
    if res:
        st.markdown(f"**Retrieval evaluator** → {badge(res['action'])}", unsafe_allow_html=True)
        ev = pd.DataFrame([{"rank": h["rank"], "document": h["title"], "source": h["kind_label"],
                            "cosine": h["score"], "evaluator score": s, "label": l}
                           for h, s, l in zip(res["all_hits"], res["scores"], res["labels"])])
        st.dataframe(heat(ev, ["cosine", "evaluator score"], 3), hide_index=True, width="stretch")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Knowledge refinement**: internal strips kept")
            if res["internal"]:
                st.dataframe(pd.DataFrame([{"strip": s["text"], "book": s["title"], "score": s["score"]}
                                           for s in res["internal"]]).style.format({"score": "{:.2f}"}),
                             hide_index=True, width="stretch")
            else:
                st.caption("None: the retrieval was judged Incorrect.")
        with c2:
            st.markdown("**Web search fallback**" + (f": query “{esc(res['web_query'])}”" if res["web_query"] else ""))
            if res["external"]:
                st.dataframe(pd.DataFrame([{"strip": s["text"], "source": s["title"], "score": s["score"]}
                                           for s in res["external"]]).style.format({"score": "{:.2f}"}),
                             hide_index=True, width="stretch")
            elif res["web_query"]:
                st.caption("No web results" + (f" ({res['web_error']})" if res["web_error"] else "") + ".")
            else:
                st.caption("Not needed: the retrieval was judged Correct.")
        st.markdown("**CRAG answer**")
        answer_box(res["answer"])
        st.caption(f"Ground truth: {q['ground_truth']} · {res['llm_calls']} LLM calls")
        st.markdown("**Steps**")
        for s in res["steps"]:
            st.markdown(f"- **{s['step']}**: {s['detail']}")

# ===========================================================================
# 4. GraphRAG
# ===========================================================================
with tabs[3]:
    show('<div class="callout"><b>GraphRAG</b> (Microsoft, 2024): extract entities and relationships → knowledge '
         'graph → community detection (Leiden) → community summaries at several levels. A question is mapped to '
         'entities (<b>local search</b>) or to community summaries (<b>global search</b>), which helps with '
         'multi-hop and open-ended questions.</div>')
    g1, g2, g3 = st.columns(3)
    use_llm_g = g1.toggle("LLM entity extraction and summaries", False, disabled=not cfg.ready,
                          help="About 6 calls for entities and one per community for summaries. Otherwise: "
                               "catalog fields, keywords, and capitalized names from the synopses.")
    resolution = g2.select_slider("Leiden resolution", [0.3, 0.5, 0.8, 1.0, 1.5, 2.0], 1.0,
                                  help="Higher = more, smaller communities.")
    g = get_graph(new_engine(), use_llm_g and cfg.ready, resolution, cfg.model_id if use_llm_g else "")
    G = g.G
    types = pd.Series([d["type"] for _, d in G.nodes(data=True)]).value_counts()
    g3.metric("Graph", f"{G.number_of_nodes()} nodes · {G.number_of_edges()} edges")
    st.caption("Nodes: " + " · ".join(f"{t} {n}" for t, n in types.items()) + f" · communities: "
               f"{len(set(g.levels[0].values()))} (level 0), {len(set(g.levels[1].values()))} (level 1) · {g.method}")

    q_id = st.selectbox("Question", [q["id"] for q in QA], index=[q["id"] for q in QA].index("q11"),
                        format_func=qa_label, key="gr_q")
    q = QA_BY_ID[q_id]
    eng = new_engine()
    gkey = (use_llm_g, resolution)
    loc = memo(("local", q_id, gkey), GR.answer_local, eng, g, q["question"])
    glo = memo(("global", q_id, gkey), GR.answer_global, eng, g, q["question"], 0, 4)
    std = memo(("std", q_id, None), EN.standard_rag, eng, q["question"])
    c1, c2, c3 = st.columns(3)
    for col, r, name in [(c1, std, "Standard RAG"), (c2, loc, "GraphRAG · local search"),
                         (c3, glo, "GraphRAG · global search")]:
        with col:
            st.markdown(f"**{name}**")
            if r:
                answer_box(r["answer"])
                for s in r["steps"]:
                    st.caption(f"{s['step']}: {s['detail']}")
    st.caption(f"Ground truth: {q['ground_truth']}")

    if loc and loc["local"]["seeds"]:
        seeds = loc["local"]["seeds"]
        nodes = GR.neighbourhood(G, seeds + loc["local"]["books"], 55)
        pos = GR.layout(G, nodes)
        nd = pd.DataFrame([{"x": pos[n][0], "y": pos[n][1], "label": G.nodes[n]["label"], "type": G.nodes[n]["type"],
                            "seed": n in seeds, "answer book": n in loc["local"]["books"]} for n in nodes])
        ed = pd.DataFrame([{"x": pos[a][0], "y": pos[a][1], "x2": pos[b][0], "y2": pos[b][1], "rel": d["rel"]}
                           for a, b, d in G.subgraph(nodes).edges(data=True)])
        doms = list(GR.TYPE_COLOR)
        edges = alt.Chart(ed).mark_rule(opacity=0.35, color="#868e96").encode(
            x=alt.X("x:Q", axis=None), y=alt.Y("y:Q", axis=None), x2="x2:Q", y2="y2:Q", tooltip=["rel"])
        pts = alt.Chart(nd).mark_circle().encode(
            x=alt.X("x:Q", axis=None), y=alt.Y("y:Q", axis=None),
            color=alt.Color("type:N", scale=alt.Scale(domain=doms, range=[GR.TYPE_COLOR[t] for t in doms]),
                            legend=alt.Legend(orient="bottom")),
            size=alt.condition("datum.seed", alt.value(420), alt.value(110)), tooltip=["label", "type"])
        labels = alt.Chart(nd).mark_text(dy=-11, fontSize=11).encode(x=alt.X("x:Q", axis=None), y=alt.Y("y:Q", axis=None),
                                                                     text="label",
                                                                     opacity=alt.condition("datum.seed || datum['answer book']",
                                                                                           alt.value(1), alt.value(0.6)))
        st.altair_chart((edges + pts + labels).properties(height=470, title="Neighbourhood of the entities found in the "
                        "question (large dots)"), width="stretch")
        with st.expander(f"{len(loc['local']['facts'])} facts used as context"):
            st.text("\n".join(loc["local"]["facts"]))

    st.subheader("Communities")
    lvl = st.radio("Level", [0, 1], horizontal=True, format_func=lambda x: "0 (coarse)" if x == 0 else "1 (fine)")
    rows = []
    for (li, cid), text in g.summaries.items():
        if li != lvl:
            continue
        mem = GR.members(G, g.levels[li], cid)
        books = [G.nodes[n]["label"] for n in mem if G.nodes[n]["type"] == "buku"]
        rows.append({"community": cid, "nodes": len(mem), "books": len(books), "summary": text})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=320)
    if glo:
        st.markdown("**Global search, map step**: partial answers from the most similar communities")
        st.dataframe(pd.DataFrame(glo["partials"])[["community", "similarity", "score", "answer"]].style.format(
            {"similarity": "{:.3f}", "score": "{:.0f}"}), hide_index=True, width="stretch")

# ===========================================================================
# 5. RAGAS
# ===========================================================================
with tabs[4]:
    show('<div class="formula">faithfulness       = claims in the answer supported by the contexts / all claims\n'
         'answer_relevancy   = mean cos(question, questions generated from the answer)\n'
         'context_precision  = Σ_k (precision@k · v_k) / relevant contexts in the top K\n'
         'context_recall     = ground-truth sentences attributable to the contexts / all ground-truth sentences\n'
         'answer_correctness = 0.75 · factual F1 + 0.25 · semantic similarity   (extra, not in the lecture)</div>')
    eng = new_engine()
    judge_llm = cfg.ready and st.toggle("LLM judge (the RAGAS method)", True, key="judge")
    if not cfg.ready:
        st.caption("No API key: the **offline judge** is used. A claim is one sentence of the answer and counts as "
                   "supported when ≥ 60% of its content words are in the contexts; answer relevancy is "
                   "cosine(question, answer).")

    st.subheader("The lecture's example")
    ex = RE.SLIDE_EXAMPLE

    def slide_rows(judge: bool) -> list[dict]:
        out = []
        for i in range(2):
            f = RE.faithfulness(eng, ex["answer"][i], ex["contexts"][i], judge)
            a = RE.answer_relevancy(eng, ex["question"][i], ex["answer"][i], judge)
            c = RE.context_recall(eng, ex["ground_truth"][i], ex["contexts"][i], judge)
            out.append({"question": ex["question"][i], "faithfulness": f["score"], "answer_relevancy": a["score"],
                        "context_precision": RE.context_precision([True]), "context_recall": c["score"]})
        return out
    rows = memo(("slide", judge_llm), slide_rows, judge_llm) or []
    st.dataframe(heat(pd.DataFrame(rows), ["faithfulness", "answer_relevancy", "context_precision", "context_recall"]),
                 hide_index=True, width="stretch")
    st.caption("The answers and ground truths are Indonesian while the contexts are English, so the offline judge "
               "(word overlap) finds almost no support: an example of why RAGAS uses an LLM judge. The lecture's "
               "code leaves evaluate() commented out because it needs an LLM API.")

    st.subheader("Evaluate one answer")
    e1, e2 = st.columns(2)
    q_id = e1.selectbox("Question", [q["id"] for q in QA if q["books"]], index=0, format_func=qa_label, key="rg_q")
    pattern = e2.selectbox("Pattern", ["Standard RAG", "Self-RAG", "CRAG", "GraphRAG (local)", "GraphRAG (global)"])
    q = QA_BY_ID[q_id]
    g = get_graph(new_engine(), False, 1.0, "")
    runner = {"Standard RAG": lambda: EN.standard_rag(eng, q["question"]),
              "Self-RAG": lambda: selfrag.run(eng, q["question"], TITLES, get_threshold(settings, model_choice)),
              "CRAG": lambda: crag.run(eng, q["question"], TITLES),
              "GraphRAG (local)": lambda: GR.answer_local(eng, g, q["question"]),
              "GraphRAG (global)": lambda: GR.answer_global(eng, g, q["question"])}[pattern]
    res = memo(("ragas-run", q_id, pattern), runner)
    if res:
        answer_box(res["answer"])
        st.caption(f"Ground truth: {q['ground_truth']}")
        ev = memo(("ragas-eval", q_id, pattern, judge_llm), RE.evaluate_one, eng, q["question"], res,
                  q["ground_truth"], q["books"], judge_llm) or RE.evaluate_one(
            eng, q["question"], res, q["ground_truth"], q["books"], False)
        st.dataframe(heat(pd.DataFrame([{k: v for k, v in ev.items() if not k.startswith("_")}]),
                          ["faithfulness", "answer_relevancy", "context_precision", "context_recall",
                           "answer_correctness"]), hide_index=True, width="stretch")
        d = ev["_detail"]
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Faithfulness: claims**")
            st.dataframe(pd.DataFrame({"claim": d["faithfulness"]["claims"],
                                       "supported": ["✓" if v else "✗" for v in d["faithfulness"]["verdicts"]],
                                       **({"words in context": [f"{r:.0%}" for r in d["faithfulness"]["ratios"]]}
                                          if "ratios" in d["faithfulness"] else {})}), hide_index=True, width="stretch")
            st.markdown("**Context precision: relevant contexts in rank order**")
            st.write(" ".join("✓" if f else "✗" for f in d["flags"]) or "—")
            st.caption("A context counts as relevant when it comes from, or names, a book in the ground truth.")
        with c2:
            st.markdown("**Context recall: ground-truth sentences**")
            st.dataframe(pd.DataFrame({"sentence": d["context_recall"]["sentences"],
                                       "in context": ["✓" if v else "✗" for v in d["context_recall"]["verdicts"]]}),
                         hide_index=True, width="stretch")
            if d["answer_relevancy"].get("questions"):
                st.markdown("**Answer relevancy: questions written from the answer**")
                st.dataframe(pd.DataFrame({"question": d["answer_relevancy"]["questions"],
                                           "cosine to the real question": d["answer_relevancy"]["sims"]}),
                             hide_index=True, width="stretch")
            ac = d["answer_correctness"]
            st.caption(f"Answer correctness: F1 {ac['f1']:.2f} (content words shared with the ground truth), "
                       f"semantic {ac['semantic']:.2f}.")

# ===========================================================================
# 6. Compare
# ===========================================================================
with tabs[5]:
    st.markdown("**Modular RAG** treats these patterns as LEGO blocks joined in different flows: **linear** "
                "(Standard RAG), **conditional** (Self-RAG decides whether to retrieve), **branching** (CRAG: "
                "Correct / Incorrect / Ambiguous; GraphRAG: local or global), and **loop** (FLARE in Session 10 "
                "retrieves again while writing). Here every pattern answers the same test questions and is scored "
                "with the RAGAS metrics.")
    PATTERNS = ["Standard RAG", "Self-RAG", "CRAG", "GraphRAG (local)", "GraphRAG (global)"]
    pats = st.multiselect("Patterns", PATTERNS, PATTERNS)
    default_ids = [q["id"] for q in QA] if not cfg.ready else ["q01", "q09", "q11", "q14", "q16", "q22"]
    ids = st.multiselect("Questions", [q["id"] for q in QA], default_ids, format_func=qa_label,
                         help="With an LLM, each question costs about 4–8 calls per pattern; free tiers have rate limits.")
    judge_c = cfg.ready and st.toggle("LLM judge", False, key="judge_c")
    if st.button("Run comparison", key="cmp"):
        g = get_graph(new_engine(), False, 1.0, "")
        th = get_threshold(settings, model_choice)
        rows, prog = [], st.progress(0.0)
        total = max(1, len(ids) * len(pats))
        for i, qid in enumerate(ids):
            q = QA_BY_ID[qid]
            for j, p in enumerate(pats):
                eng = new_engine()
                t0 = time.perf_counter()
                fn = {"Standard RAG": lambda: EN.standard_rag(eng, q["question"]),
                      "Self-RAG": lambda: selfrag.run(eng, q["question"], TITLES, th),
                      "CRAG": lambda: crag.run(eng, q["question"], TITLES),
                      "GraphRAG (local)": lambda: GR.answer_local(eng, g, q["question"]),
                      "GraphRAG (global)": lambda: GR.answer_global(eng, g, q["question"])}[p]
                res = run_safely(fn)
                if res:
                    ev = RE.evaluate_one(eng, q["question"], res, q["ground_truth"], q["books"], judge_c)
                    rows.append({"pattern": p, "id": qid, "type": q["type"], "answer": res["answer"],
                                 **{k: v for k, v in ev.items() if not k.startswith("_")},
                                 "LLM calls": res["llm_calls"], "seconds": time.perf_counter() - t0})
                prog.progress((i * len(pats) + j + 1) / total)
        if rows:
            df = pd.DataFrame(rows)
            st.session_state["cmp_df"] = df
    if "cmp_df" in st.session_state:
        df = st.session_state["cmp_df"]
        metrics = ["faithfulness", "answer_relevancy", "context_precision", "context_recall", "answer_correctness"]
        summ = df.groupby("pattern", sort=False)[metrics + ["LLM calls", "seconds"]].mean().reset_index()
        st.dataframe(heat(summ, metrics, extra={"LLM calls": "{:.1f}", "seconds": "{:.2f}"}), hide_index=True,
                     width="stretch")
        by_type = df.pivot_table(index="type", columns="pattern", values="answer_correctness", aggfunc="mean")
        st.markdown("**Answer correctness by question type**")
        st.dataframe(heat(by_type.reset_index(), list(by_type.columns), 2), hide_index=True, width="stretch")
        with st.expander("Every answer"):
            st.dataframe(df[["pattern", "id", "type", "answer", *metrics]], hide_index=True, width="stretch")
        st.caption("Context precision is empty (—) for questions whose answer is not in the collection. A pattern that "
                   "answers without context (Self-RAG with [Retrieve] = No, CRAG with nothing kept) gets faithfulness "
                   "0, as RAGAS does when there is no context to support the answer. "
                   "Without an LLM the answers are extractive, so faithfulness is high by construction and answer "
                   "correctness is low for questions that need a sentence to be written.")
