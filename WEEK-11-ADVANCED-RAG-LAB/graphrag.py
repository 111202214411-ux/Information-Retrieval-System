"""
graphrag.py: GraphRAG (Microsoft, 2024) on the Bookshelf catalog.

    1. Extract entities and relationships from the documents -> knowledge graph
    2. Community detection (Leiden) -> topic clusters, run hierarchically (communities, then sub-communities)
    3. Write a summary for every community
    4. Answer:  local search   entities in the question -> their neighbourhood in the graph -> facts + books
                global search  map: ask every relevant community summary; reduce: combine the partial answers

Entities come from the structured catalog fields (author, genre, series, publisher, subgenre, keywords) and
from the synopses: capitalized names found by a simple rule-based extractor, or, with an API key, by the LLM.
Communities use the Leiden algorithm (leidenalg); if it is not installed, networkx's Louvain is used.

This module does not depend on Streamlit.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

import networkx as nx
import numpy as np

import kb
import llm as L
import textutil as T
from engine import Engine, result

REL_LABEL = {"ditulis_oleh": "written by", "bergenre": "genre", "bagian_dari_seri": "part of series",
             "diterbitkan_oleh": "published by", "bertema": "theme", "menyebut": "mentions"}
TYPE_COLOR = {"buku": "#0b7285", "orang": "#cf3a3f", "genre": "#e8a028", "seri": "#5f3dc4", "penerbit": "#2b8a3e",
              "tema": "#1971c2", "entitas": "#495057"}
HUB_TYPES = {"genre", "penerbit", "tema"}          # many books share these: do not walk through them twice

_NAME = re.compile(r"(?<![\w])([A-Z][\w'’.-]*(?:\s+(?:[A-Z][\w'’.-]*|(?:de|van|der|bin|von)\b))*)")
_SKIP_WORDS = set("""Di Dan Ia Mereka Dengan Setelah Ketika Saat Sebagai Seorang Sang Bersama Dibimbing Kisah Cerita
Komik Novel Buku Karangan Lewat Dua Tiga Sepuluh Lima Setiap Suatu Sementara Sesudahnya Bertahun Banyak Hidupnya
Petualangan Perasaan Jilid Teksnya Kaba Lebih Ketika Kelak Putrinya Sumbernya Halaman Tahun Pada Dari Untuk Ini Itu
Makhluk Penyelidikannya Keluarga Pria Ilmuwan Pengacara Seekor Para Raja Ratu Si Kisahnya Kisah-kisahnya Umat Robot
Alat-alat Petunjuk Perkara Dituturkan Bertahun-tahun EPUB PDF CBZ Detektif Kakak-beradik Layang-layang""".split())

ENTITY_PROMPT = """Ekstrak entitas penting (tokoh, tempat, organisasi, benda penting) dan relasinya dari sinopsis
buku berikut. Hanya yang disebut eksplisit.

{books}

Balas JSON: {{"items": [{{"book": "judul", "entities": [{{"name": "...", "type": "tokoh|tempat|organisasi|benda"}}],
"relations": [{{"source": "...", "relation": "...", "target": "..."}}]}}, ...]}}"""

COMMUNITY_PROMPT = """Tulis ringkasan komunitas dari sebuah knowledge graph koleksi buku (3-4 kalimat, bahasa
Indonesia): buku apa saja di dalamnya, apa yang menghubungkan mereka (pengarang, seri, genre, tema, tokoh, tempat),
dan tema bersamanya.

Fakta:
{facts}

Ringkasan:"""

MAP_PROMPT = """Berdasarkan ringkasan komunitas ini, jawab pertanyaan sebisanya (2-3 kalimat). Beri juga skor 0-100
seberapa membantu ringkasan ini untuk pertanyaan.

Ringkasan komunitas:
{summary}

Pertanyaan: {question}

Balas JSON: {{"answer": "...", "score": 0-100}}"""

REDUCE_PROMPT = """Gabungkan jawaban-jawaban parsial dari beberapa komunitas knowledge graph menjadi satu jawaban
yang utuh dan ringkas, dalam bahasa pertanyaan. Abaikan yang tidak relevan.

Pertanyaan: {question}

Jawaban parsial (dengan skor kegunaan):
{partials}

Jawaban akhir:"""


def node_id(kind: str, label: str) -> str:
    return f"{kind}:{label.strip().lower()}"


def extract_names(synopsis: str, title: str) -> list[str]:
    """Rule-based named-entity extraction: runs of capitalized words, minus sentence-initial common words."""
    title_l = title.lower()
    out = []
    for sent in re.split(r"(?<=[.!?])\s+", synopsis):
        for m in _NAME.finditer(sent):
            name = m.group(1).strip(" .,’'")
            parts = name.split()
            while parts and parts[0] in _SKIP_WORDS:
                parts = parts[1:]
            while parts and parts[-1].lower() in {"de", "van", "der", "bin", "von"}:
                parts = parts[:-1]
            name = " ".join(parts)
            if len(name) < 3 or name.lower() in title_l or name in _SKIP_WORDS:
                continue
            if m.start() == 0 and len(parts) == 1 and name.lower() in T.STOP:
                continue
            out.append(name)
    return list(dict.fromkeys(out))


@dataclass
class Graph:
    G: nx.Graph
    levels: list[dict] = field(default_factory=list)        # [{node: community id}] per level
    summaries: dict = field(default_factory=dict)            # (level, cid) -> text
    method: str = ""


def build_graph(eng: Engine | None = None, use_llm: bool = False) -> nx.Graph:
    G = nx.Graph()
    books = list(kb.book_meta().values())

    def add(kind, label, **attrs):
        nid = node_id(kind, label)
        if nid not in G:
            G.add_node(nid, label=label.strip(), type=kind, **attrs)
        return nid

    def link(a, b, rel, book):
        if G.has_edge(a, b):
            G[a][b]["books"].add(book)
            G[a][b]["weight"] += 1
        else:
            G.add_edge(a, b, rel=rel, books={book}, weight=1)

    for b in books:
        t = b["judul"]
        bn = add("buku", t, synopsis=b["sinopsis"], year=b.get("tahun"))
        for a in re.split(r";\s*", b["pengarang"]):
            link(bn, add("orang", a), "ditulis_oleh", t)
        for g in [b["genre"], *(b.get("genre_tambahan") or [])]:
            link(bn, add("genre", g), "bergenre", t)
        if b.get("seri"):
            link(bn, add("seri", b["seri"]), "bagian_dari_seri", t)
        if b.get("penerbit"):
            link(bn, add("penerbit", b["penerbit"]), "diterbitkan_oleh", t)
        for s in b.get("subgenre") or []:
            link(bn, add("tema", s), "bertema", t)
        names = {n.lower(): n for n in extract_names(b["sinopsis"], t)}
        for k in b.get("kata_kunci") or []:
            names.setdefault(k.lower(), k)
        for n in names.values():
            if node_id("orang", n) in G:                      # the author mentioned again
                continue
            link(bn, add("entitas", n), "menyebut", t)

    if use_llm and eng is not None and eng.has_llm:
        for i in range(0, len(books), 10):
            batch = books[i:i + 10]
            text = "\n\n".join(f"Judul: {b['judul']}\nSinopsis: {b['sinopsis']}" for b in batch)
            js = eng.llm_json(ENTITY_PROMPT.format(books=text), 1500, "entity extraction") or {}
            for item in js.get("items", []) if isinstance(js, dict) else []:
                t = item.get("book")
                bn = node_id("buku", t or "")
                if bn not in G:
                    continue
                for e in item.get("entities", []):
                    if e.get("name"):
                        link(bn, add("entitas", e["name"], etype=e.get("type", "")), "menyebut", t)
                for r in item.get("relations", []):
                    s, o = r.get("source"), r.get("target")
                    if s and o:
                        sa = node_id("entitas", s) if node_id("entitas", s) in G else add("entitas", s)
                        ob = node_id("entitas", o) if node_id("entitas", o) in G else add("entitas", o)
                        if sa != ob:
                            link(sa, ob, str(r.get("relation", "terkait"))[:40], t)
    return G


def _partition(G: nx.Graph, resolution: float, seed: int = 0) -> tuple[list[set], str]:
    if G.number_of_edges() == 0:
        return [set(G.nodes)], "none"
    try:
        import igraph as ig
        import leidenalg
        nodes = sorted(G.nodes)                       # fixed order: Leiden with a seed is then reproducible
        idx = {n: i for i, n in enumerate(nodes)}
        g = ig.Graph(n=len(nodes), edges=[(idx[a], idx[b]) for a, b in G.edges])
        g.es["weight"] = [G[a][b].get("weight", 1) for a, b in G.edges]
        part = leidenalg.find_partition(g, leidenalg.RBConfigurationVertexPartition, weights="weight",
                                        resolution_parameter=resolution, seed=seed)
        return [{nodes[i] for i in c} for c in part], "Leiden"
    except ImportError:
        comms = nx.community.louvain_communities(G, weight="weight", resolution=resolution, seed=seed)
        return [set(c) for c in comms], "Louvain (leidenalg not installed)"


def detect_communities(G: nx.Graph, resolution: float = 1.0, sub_resolution: float = 1.0,
                       min_split: int = 15) -> tuple[list[dict], str]:
    """Level 0: communities of the whole graph. Level 1: each community of min_split nodes or more is split again."""
    top, method = _partition(G, resolution)
    top = sorted(top, key=lambda c: (-len(c), min(c)))
    lvl0 = {n: i for i, c in enumerate(top) for n in c}
    lvl1, nxt = {}, 0
    for i, c in enumerate(top):
        subs = [c]
        if len(c) >= min_split:
            subs, _ = _partition(G.subgraph(c).copy(), sub_resolution)
        for s in sorted(subs, key=lambda c: (-len(c), min(c))):
            for n in s:
                lvl1[n] = nxt
            nxt += 1
    return [lvl0, lvl1], method


def members(G: nx.Graph, level: dict, cid: int) -> list[str]:
    return [n for n, c in level.items() if c == cid]


def community_facts(G: nx.Graph, nodes: list[str], max_facts: int = 40) -> list[str]:
    ns = set(nodes)
    facts = []
    for a, b, d in G.subgraph(ns).edges(data=True):
        src, dst = (a, b) if G.nodes[a]["type"] == "buku" else (b, a)
        facts.append(f"{G.nodes[src]['label']} —{d['rel']}→ {G.nodes[dst]['label']}")
    return facts[:max_facts]


def template_summary(G: nx.Graph, nodes: list[str], cid: int) -> str:
    by = defaultdict(list)
    for n in nodes:
        by[G.nodes[n]["type"]].append(n)
    deg = lambda n: G.degree(n)
    books = [G.nodes[n]["label"] for n in sorted(by["buku"], key=deg, reverse=True)]
    parts = [f"Komunitas {cid} berisi {len(nodes)} node"]
    if books:
        parts.append(f"{len(books)} buku: " + ", ".join(books[:10]) + (" dan lainnya" if len(books) > 10 else ""))
    for typ, name in [("orang", "pengarang"), ("seri", "seri"), ("genre", "genre"), ("tema", "tema"),
                      ("penerbit", "penerbit"), ("entitas", "entitas")]:
        if by[typ]:
            top = sorted(by[typ], key=deg, reverse=True)[:6]
            parts.append(f"{name}: " + ", ".join(G.nodes[n]["label"] for n in top))
    syn = [G.nodes[n].get("synopsis", "") for n in sorted(by["buku"], key=deg, reverse=True)[:2]]
    text = ". ".join(parts) + "."
    if any(syn):
        text += " " + " ".join(T.sentences(s)[0] for s in syn if s and T.sentences(s))
    return text


def summarize_communities(G: nx.Graph, levels: list[dict], eng: Engine | None = None, use_llm: bool = False,
                          min_size: int = 3) -> dict:
    out = {}
    for li, lvl in enumerate(levels):
        for cid in sorted(set(lvl.values())):
            nodes = members(G, lvl, cid)
            if len(nodes) < min_size:
                continue
            if use_llm and eng is not None and eng.has_llm and li == 0:
                facts = "\n".join(community_facts(G, nodes))
                try:
                    out[(li, cid)] = eng.llm(COMMUNITY_PROMPT.format(facts=facts), 300, temperature=0.0,
                                             purpose="community summary")
                    continue
                except Exception:
                    pass
            out[(li, cid)] = template_summary(G, nodes, cid)
    return out


def build(eng: Engine | None = None, use_llm: bool = False, resolution: float = 1.0) -> Graph:
    G = build_graph(eng, use_llm)
    levels, method = detect_communities(G, resolution)
    return Graph(G, levels, summarize_communities(G, levels, eng, use_llm), method)


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------
def match_entities(G: nx.Graph, question: str) -> list[str]:
    qw = " " + " ".join(T.words(question)) + " "
    found = []
    for n, d in G.nodes(data=True):
        lw = " ".join(T.words(d["label"]))
        if len(lw) >= 3 and lw not in T.STOP and f" {lw} " in qw:
            found.append(n)
    # drop matches contained in a longer match ("bumi" inside "bumi manusia")
    labels = {n: " ".join(T.words(G.nodes[n]["label"])) for n in found}
    keep = [n for n in found if not any(n != o and labels[n] in labels[o] and len(labels[n]) < len(labels[o])
                                        for o in found)]
    return sorted(keep, key=lambda n: (G.nodes[n]["type"] != "buku", -len(labels[n])))


def local_search(g: Graph, question: str, max_books: int = 6, depth: int = 2) -> dict:
    G = g.G
    seeds = match_entities(G, question)
    book_score, paths = Counter(), {}
    for s in seeds:
        dist = {s: 0}
        frontier = [s]
        parent = {s: None}
        for d in range(1, depth + 1):
            nxt = []
            for u in frontier:
                if d > 1 and G.nodes[u]["type"] in HUB_TYPES:
                    continue
                for v in G.neighbors(u):
                    if v not in dist:
                        dist[v] = d
                        parent[v] = u
                        nxt.append(v)
            frontier = nxt
        for v, dv in dist.items():
            if G.nodes[v]["type"] == "buku":
                book_score[v] += 1.0 / (1 + dv)
                p, path = v, []
                while parent[p] is not None:
                    path.append((parent[p], p))
                    p = parent[p]
                paths.setdefault(v, []).append(path[::-1])
    books = [b for b, _ in book_score.most_common(max_books)]
    facts = []
    for b in books:
        for path in paths.get(b, []):
            for a, c in path:
                src, dst = (a, c) if G.nodes[a]["type"] == "buku" else (c, a)
                f = f"{G.nodes[src]['label']} —{G[a][c]['rel']}→ {G.nodes[dst]['label']}"
                if f not in facts:
                    facts.append(f)
    return {"seeds": seeds, "books": books, "scores": {b: book_score[b] for b in books}, "facts": facts}


def answer_local(eng: Engine, g: Graph, question: str) -> dict:
    c0 = eng.calls
    ls = local_search(g, question)
    meta = kb.book_meta()
    ctx = []
    if ls["facts"]:
        ctx.append({"title": "Knowledge graph", "kind_label": "facts", "text": "\n".join(ls["facts"][:30])})
    for b in ls["books"]:
        label = g.G.nodes[b]["label"]
        ctx.append({"title": label, "kind_label": "catalog card", "text": kb.card_text(meta[label])})
    if eng.has_llm or not ls["facts"]:
        answer, mode = eng.generate(question, ctx, 3)
    else:                                             # offline: state what the graph walk found
        seeds = set(ls["seeds"])
        found = [g.G.nodes[b]["label"] for b in ls["books"] if b not in seeds][:4]
        answer = "Menurut knowledge graph: " + "; ".join(ls["facts"][:4]) + "." + (
            " Buku lain yang terhubung: " + ", ".join(found) + "." if found else "")
        mode = "graph facts"
    steps = [{"step": "Entities in the question", "detail": ", ".join(g.G.nodes[s]["label"] + f" ({g.G.nodes[s]['type']})"
                                                                       for s in ls["seeds"]) or "none found"},
             {"step": "Graph neighbourhood", "detail": f"{len(ls['facts'])} facts within 2 hops → books: "
                                                       + ", ".join(g.G.nodes[b]["label"] for b in ls["books"])},
             {"step": "Generate", "detail": "from facts + catalog cards"}]
    return result("GraphRAG (local)", answer, ctx, steps, eng, c0, mode, local=ls)


def answer_global(eng: Engine, g: Graph, question: str, level: int = 0, top: int = 4) -> dict:
    c0 = eng.calls
    keys = [k for k in g.summaries if k[0] == level]
    texts = [g.summaries[k] for k in keys]
    sims = eng.cos(question, texts)
    order = np.argsort(-sims)[:top]
    partials = []
    for i in order:
        k = keys[i]
        if eng.has_llm:
            js = eng.llm_json(MAP_PROMPT.format(summary=texts[i], question=question), 300, "map") or {}
            partials.append({"community": k[1], "answer": js.get("answer", ""), "score": float(js.get("score", 0) or 0),
                             "similarity": float(sims[i]), "summary": texts[i]})
        else:
            partials.append({"community": k[1], "answer": texts[i], "score": float(sims[i]) * 100,
                             "similarity": float(sims[i]), "summary": texts[i]})
    partials.sort(key=lambda p: -p["score"])
    ctx = [{"title": f"Komunitas {p['community']}", "kind_label": f"community summary L{level}", "text": p["summary"]}
           for p in partials]
    if eng.has_llm:
        txt = "\n\n".join(f"(skor {p['score']:.0f}) {p['answer']}" for p in partials if p["score"] > 0)
        answer = eng.llm(REDUCE_PROMPT.format(question=question, partials=txt or "-"), 500, purpose="reduce")
        mode = "llm"
    else:
        answer, mode = eng.generate(question, ctx, 3)
    steps = [{"step": "Rank communities", "detail": f"{len(keys)} summaries at level {level} by cosine → top {len(partials)}"},
             {"step": "Map", "detail": "partial answer + helpfulness score per community" if eng.has_llm
              else "without an LLM the summaries themselves are the partial answers"},
             {"step": "Reduce", "detail": "combine the partial answers"}]
    return result("GraphRAG (global)", answer, ctx, steps, eng, c0, mode, partials=partials)


def layout(G: nx.Graph, nodes: list[str], seed: int = 1) -> dict:
    H = G.subgraph(nodes)
    return nx.spring_layout(H, seed=seed, k=1.2 / np.sqrt(max(len(nodes), 1)), weight=None)


def neighbourhood(G: nx.Graph, seeds: list[str], max_nodes: int = 60) -> list[str]:
    keep = list(dict.fromkeys(seeds))
    for s in seeds:
        for v in G.neighbors(s):
            if len(keep) >= max_nodes:
                break
            keep.append(v)
            if G.nodes[v]["type"] not in HUB_TYPES:
                for w in G.neighbors(v):
                    if len(keep) >= max_nodes:
                        break
                    if G.nodes[w]["type"] == "buku":
                        keep.append(w)
    return list(dict.fromkeys(keep))
