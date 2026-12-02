# 🛠️ Advanced RAG Lab: Self-RAG, CRAG, GraphRAG & RAGAS

An interactive lab for the **advanced RAG patterns** that fix the weak points of the standard pipeline, built
with Python and Streamlit on the same **Bookshelf collection** as Session 10's lab (58 catalog cards, plot
summaries, and public-domain full texts). It shows the five limits of standard RAG on real questions, runs
**Self-RAG** with its reflection tokens, **CRAG** with a retrieval evaluator and a Wikipedia fallback, and
**GraphRAG** with a knowledge graph, Leiden communities, and local and global search. Every answer can be scored
with the **RAGAS** metrics, and all patterns can be compared on the same 24 test questions.

This project was built for **Session 11: RAG II, Self-RAG, CRAG & GraphRAG** of the **Information Retrieval
Systems** course (*Sistem Temu Kembali Informasi*, STKI). It follows the *RAG Pipeline Lab* of Session 10.

🔗 **Live demo:** https://information-retrieval-system-nnf5vds3xdatbeujksvxmg.streamlit.app/

## View

The full interface: the knowledge base and LLM settings in the sidebar, the evolution of RAG architectures at the
top, and the *Limits of standard RAG* tab.

![Advanced RAG Lab view](docs/app-view.png)

## Table of contents

- [View](#view)
- [Features](#features)
- [Screenshots](#screenshots)
- [Data](#data)
- [How it works](#how-it-works)
- [Worked examples](#worked-examples)
- [Results](#results)
- [Notes on the course material](#notes-on-the-course-material)
- [Setting up the LLM](#setting-up-the-llm)
- [Project structure](#project-structure)
- [Running locally](#running-locally)
- [Deploying to Streamlit Community Cloud](#deploying-to-streamlit-community-cloud)
- [Limitations](#limitations)
- [References](#references)

---

## Features

- **The limits of standard RAG, on real questions.** One test question for each problem in the lecture: always
  retrieve, no quality control, single-hop only, no self-correction, and context dilution, with what standard
  RAG retrieved and answered. A chart of precision and recall of the context as k grows.
- **Self-RAG.** The four reflection tokens, step by step: `[Retrieve]` (is retrieval needed?), `[IsRel]` for every
  retrieved document, one candidate answer per relevant document, `[IsSup]` and `[IsUse]` for every candidate, and
  the selection by the weighted score. Side by side with standard RAG.
- **CRAG.** The retrieval evaluator's score for every document, the decision (**Correct / Ambiguous /
  Incorrect**) with adjustable upper and lower thresholds, knowledge refinement into "strips", and a web search
  fallback on Wikipedia (Indonesian first, then English) with query rewriting.
- **GraphRAG.** A knowledge graph of the catalog (books, authors, genres, series, publishers, themes, and the
  people and places named in the synopses), hierarchical **Leiden** communities with a summary each, **local
  search** (entities in the question → their neighbourhood → facts) and **global search** (map-reduce over
  community summaries), with a drawing of the neighbourhood the answer came from.
- **RAGAS.** Faithfulness, answer relevancy, context precision and context recall (plus answer correctness), with
  every intermediate step: the claims and their verdicts, the questions written back from the answer, which
  contexts were relevant, which ground-truth sentences were found. The lecture's two-question example is included.
- **Compare.** Every pattern on the same questions, scored with RAGAS, broken down by question type, with the
  number of LLM calls each pattern needs.
- **Works without an API key.** The critics, the evaluator, and the judge then use transparent heuristics (word
  coverage, cosine similarity, a title check) and the answers are extractive. With a free Groq or Gemini key, the
  LLM does each of these jobs, the way the papers describe.

## Screenshots

As in Session 10, the screenshots use the offline **LSA** embeddings and **no LLM** (the heuristic critics and
extractive answers), because the environment where they were taken can neither download models nor reach an
LLM API or Wikipedia. In the deployed app the numbers and answers will be different.

**Self-RAG** on *Berapa hasil 12 dikali 12?*: `[Retrieve] = No`, so it does not retrieve, while standard RAG
retrieves two novels that happen to contain the number 12.

![Self-RAG, no retrieval](docs/self-rag.png)

**Self-RAG** on a catalog question: `[IsRel]` keeps one of four documents, and the candidate is scored with
`[IsSup]` and `[IsUse]`.

![Self-RAG candidates](docs/self-rag-candidates.png)

**CRAG**: the evaluator marks the two *Time Machine* documents Correct and the other two Incorrect, and knowledge
refinement keeps six strips.

![CRAG](docs/crag.png)

**GraphRAG**: the two-hop question *Selain Memutuskan Pertalian, karya apa lagi dari pengarang yang sama?*
Standard RAG retrieves passages of the novel itself; local search walks book → author → other book.

![GraphRAG](docs/graphrag.png)

**RAGAS**: the lecture's example and one answer evaluated in detail.

![RAGAS](docs/ragas.png)

**Compare**: five patterns on all 24 questions.

![Compare](docs/compare.png)

## Data

The same knowledge base as Session 10 (see its [README](../WEEK-10-RAG-PIPELINE-LAB/README.md#the-knowledge-base)):
58 catalog cards, plot summaries of 15 foreign books, and full texts of public-domain novels, split with the
recursive splitter (800 characters, 100 overlap by default).

The test set [`data/qa.json`](data/qa.json) has 24 questions with checked ground truths, chosen so that each
pattern has something to fix:

| Type | Questions | Example | Needs |
|---|---:|---|---|
| catalog | 8 | Siapa pengarang novel Laskar Pelangi? | one catalog card |
| fulltext | 7 | What words are printed on the label of the little bottle Alice finds? | one passage of a novel |
| multi | 5 | Selain Memutuskan Pertalian, karya apa lagi dari pengarang yang sama ada di koleksi? | several books (multi-hop) |
| global | 1 | Tema apa yang sering muncul pada novel-novel lama terbitan Balai Pustaka di koleksi ini? | the whole collection |
| outside | 2 | Siapa pengarang novel Laut Bercerita? | a book that is *not* in the collection |
| general | 1 | Berapa hasil 12 dikali 12? | no retrieval at all |

## How it works

```mermaid
flowchart LR
    Q["Question"] --> SR{"Self-RAG<br/>[Retrieve]?"}
    SR -- No --> GEN0["Answer directly"]
    SR -- Yes --> RET["Retrieve top-k"]
    RET --> CR{"CRAG evaluator"}
    CR -- Correct --> REF["Refine into strips"]
    CR -- Incorrect --> WEB["Web search"]
    CR -- Ambiguous --> REF & WEB
    REF --> GEN["Generate"]
    WEB --> GEN
    Q --> KG["GraphRAG:<br/>entities → graph"]
    KG --> LOC["Local search"] --> GEN
    KG --> GLO["Global search<br/>map-reduce"] --> GEN
```

Each pattern is its own module and returns the same result (answer, contexts, steps, LLM calls), so they can be
compared and evaluated the same way.

**Self-RAG** ([`selfrag.py`](selfrag.py)). The real Self-RAG model was fine-tuned to write reflection tokens
itself; here the same decisions are made by an LLM prompted as a critic (one call per step, all documents in one
call), or, without a key, by heuristics:

| Token | With an LLM | Without an LLM |
|---|---|---|
| `[Retrieve]` | the LLM decides from the question | Yes if the question names a book or uses book words (*novel, pengarang, tokoh…*), or its top-1 cosine is above a threshold. The threshold is the 10th percentile of the top-1 cosine of 58 questions known to be about the collection, so it adapts to the embedding model. |
| `[IsRel]` | a relevance score per document | share of the question's content words in the document; a document about a different book than the one the question names is capped at 0.3 |
| `[IsSup]` | Fully / Partially / No support | share of the answer's words found in the document |
| `[IsUse]` | 1–5 | 1 + 4 × (share of the question's words in the answer) |

The best candidate maximizes `1.0 · IsRel + 1.0 · IsSup + 0.5 · (IsUse − 1)/4`, the paper's default weights.

**CRAG** ([`crag.py`](crag.py)). The evaluator gives each retrieved document a score in [0, 1] (the LLM, or word
coverage with the same title check). With the upper threshold u = 0.6 and lower threshold l = 0.3:

```
Correct    if some document scores ≥ u        → refine the documents and use them
Incorrect  if every document scores < l       → rewrite the question as a search query, search the web
Ambiguous  otherwise                          → both
```

Refinement splits the kept documents into sentences ("strips"), scores each with
`0.6 · word coverage + 0.4 · normalized cosine`, and keeps the best six in their original order. The web search
uses the Wikipedia API (no key needed) and refines the page introductions the same way.

**GraphRAG** ([`graphrag.py`](graphrag.py)).
1. *Entities and relations*: every book is a node linked to its author (`ditulis_oleh`), genres (`bergenre`),
   series, publisher, subgenres (`bertema`), keywords, and the names found in its synopsis (`menyebut`). Names are
   found by a rule-based extractor (runs of capitalized words, minus sentence-initial common words), or by the
   LLM. The default graph has 622 nodes and 902 edges.
2. *Communities*: Leiden (`leidenalg`) on the whole graph (level 0: 21 communities), then again inside every
   community of 15 nodes or more (level 1: 55). Node order is fixed, so the result is reproducible.
3. *Summaries*: one per community, from its books, authors, genres and most-connected entities (or by the LLM).
4. *Local search*: find the graph nodes named in the question, walk two hops (without crossing the large genre,
   publisher and theme hubs twice), score each reached book by 1 / (1 + distance), and answer from the facts on
   the paths plus the books' catalog cards. *Global search*: rank the community summaries by cosine, ask each
   for a partial answer with a helpfulness score (map), and combine them (reduce).

**RAGAS** ([`ragas_eval.py`](ragas_eval.py)). The `ragas` package needs an LLM API key, so the metrics are
computed directly from their definitions:

```
faithfulness       = |claims supported by the contexts| / |claims in the answer|
answer_relevancy   = mean cos(question, q_i) over questions q_i written from the answer
context_precision  = Σ_k (precision@k · v_k) / |relevant contexts in the top K|
context_recall     = |ground-truth sentences found in the contexts| / |ground-truth sentences|
answer_correctness = 0.75 · F1(answer words, ground-truth words) + 0.25 · cos(answer, ground truth)
```

With the LLM judge, the LLM extracts the claims and checks them, writes three questions from the answer, and
attributes the ground-truth sentences. The offline judge uses sentences as claims, counts a claim as supported
when at least 60% of its content words are in the contexts, and uses cos(question, answer) for relevancy. A
context is relevant for context precision when it comes from, or names, a book in the ground truth.

## Worked examples

**Multi-hop with GraphRAG.** *Selain Memutuskan Pertalian, karya apa lagi dari pengarang yang sama ada di
koleksi?* Standard RAG's top-4 are passages of *Memutuskan Pertalian* and *Azab dan Sengsara*; none mentions
another book. Local search finds the node *Memutuskan Pertalian* in the question and walks:

```
Memutuskan Pertalian —ditulis_oleh→ Tulis Sutan Sati
Tjerita Si Umbut Muda —ditulis_oleh→ Tulis Sutan Sati
```

so *Tjerita Si Umbut Muda* is two hops away and in the context. Answer correctness: standard RAG 0.08, GraphRAG
local 0.68 on the multi-hop questions (offline, see the results).

**A book that is not in the collection, with CRAG.** *Siapa pengarang novel Laut Bercerita?* The question names
a title (*novel Laut Bercerita*) that is not in the catalog, so every retrieved card (*Danur*, *Death Note*,
*One Piece*, *Bumi Manusia*: cosine 0.51–0.54) is capped at 0.2 → **Incorrect** → the question is rewritten as
*pengarang laut bercerita* and sent to Wikipedia, where the answer (Leila S. Chudori) is. Standard RAG answers
from the *Danur* card: *Pengarang: Risa Saraswati*, which is wrong.

**No retrieval with Self-RAG.** *Berapa hasil 12 dikali 12?* Top-1 cosine 0.379 is below the calibrated threshold
0.427 and the question has no book words, so `[Retrieve] = No`. Standard RAG retrieves *Memutuskan Pertalian*
and *Azab dan Sengsara* and "answers" with a sentence about a letter dated the 12th.

## Results

All 24 questions, five patterns, **offline** (LSA embeddings, heuristic critics and evaluator, extractive answers,
offline RAGAS judge, no web search):

| Pattern | Faithfulness | Answer relevancy | Context precision | Context recall | Answer correctness |
|---|---:|---:|---:|---:|---:|
| Standard RAG | 0.958 | 0.617 | 0.745 | 0.438 | 0.232 |
| Self-RAG | 0.583 | 0.431 | 0.667 | 0.417 | 0.239 |
| CRAG | 0.708 | 0.503 | 0.714 | 0.417 | 0.215 |
| GraphRAG (local) | 0.750 | 0.340 | 0.905 | 0.625 | 0.291 |
| GraphRAG (global) | 1.000 | 0.521 | 0.881 | 0.521 | 0.205 |

Answer correctness by question type:

| Type | Standard RAG | Self-RAG | CRAG | GraphRAG (local) | GraphRAG (global) |
|---|---:|---:|---:|---:|---:|
| catalog | 0.42 | 0.42 | 0.38 | 0.32 | 0.34 |
| fulltext | 0.19 | 0.22 | 0.19 | 0.04 | 0.09 |
| multi | 0.08 | 0.09 | 0.09 | 0.68 | 0.21 |
| global | 0.17 | 0.03 | 0.03 | 0.42 | 0.08 |
| outside | 0.18 | 0.16 | 0.16 | 0.18 | 0.22 |
| general | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |

- **GraphRAG local search wins where the lecture says it should**: multi-hop (0.68 against 0.08) and the global
  question, and it has the best context precision and recall. It is worse on full-text questions, because the
  graph is built from the catalog only.
- **Faithfulness is high for extractive answers by construction**: a copied sentence is always in the context.
  Self-RAG and CRAG lose faithfulness when they answer without context (`[Retrieve] = No`, or nothing kept):
  offline, the answer is then a "no context" message, which RAGAS scores 0.
- **Without an LLM, Self-RAG and CRAG mostly change *what is retrieved*, not the answer.** CRAG judged 7 of the 24
  retrievals Incorrect and 2 Ambiguous; with no web search in this environment those questions got no context.
  Self-RAG decided `[Retrieve] = No` only for the arithmetic question, which is correct.
- Context dilution (standard RAG, 21 questions with a source): precision of the context falls from 0.62 at k = 1
  to 0.37 at k = 10, while recall of the correct books rises only from 0.56 to 0.86.
- **The lecture's RAGAS example** scores 0 on faithfulness and context recall with the offline judge: the answers
  and ground truths are Indonesian and the contexts English, so word overlap finds nothing. That is why RAGAS
  uses an LLM as the judge, which can recognize a translation (switch on *LLM judge* in the app to try it).

With an LLM these numbers change completely; the *Compare* tab recomputes them with the configured LLM and judge.

## Notes on the course material

- **Self-RAG's reflection tokens are produced by a fine-tuned model.** Prompting a general LLM to write the same
  judgements (as this lab and most tutorials do) follows the idea but not the training: the paper trains a critic
  on GPT-4's judgements and uses it to teach the generator to write the tokens itself.
- **CRAG's web search** in the paper uses a commercial search API; Wikipedia is used here because it needs no
  key. The paper's knowledge refinement also uses the T5 evaluator to score strips; here strips are scored by
  word coverage and cosine.
- **GraphRAG's "Leiden"** is run hierarchically by Microsoft's implementation (communities, then
  sub-communities), which is what the two levels here do. Microsoft's pipeline extracts entities with an LLM;
  the offline extractor here only finds capitalized names and the catalog fields.
- **RAGAS's `evaluate()`** needs an LLM for faithfulness and answer relevancy, as the lecture's code comment says;
  context precision and recall need either the LLM or reference labels (here: the gold books).
- **Modular RAG** is a way of composing these blocks rather than a single algorithm: Self-RAG adds a condition,
  CRAG a branch, FLARE (Session 10) a loop.

## Setting up the LLM

Without a key, everything runs with the offline heuristics. For the LLM versions, get a free key from
[Groq](https://console.groq.com/keys) or [Google AI Studio](https://aistudio.google.com/apikey) and paste it in
the sidebar, or add it on Streamlit Community Cloud under **App settings → Secrets**:

```toml
[llm]
provider = "Groq"                 # or "Gemini", or "OpenAI-compatible" (then also set base_url)
api_key = "gsk_..."
model = "openai/gpt-oss-20b"      # optional; Gemini default: gemini-3.8-flash
```

Each question costs about 4–8 LLM calls per pattern. Results are kept for the session, so switching tabs does not
call the LLM again; the *Compare* tab uses 6 questions by default when an LLM is configured.

## Project structure

```
WEEK-11-ADVANCED-RAG-LAB/
├── app.py            # Streamlit app (user interface)
├── engine.py         # Shared engine: index, encoder, LLM, standard RAG, title detection
├── selfrag.py        # Self-RAG: [Retrieve], [IsRel], [IsSup], [IsUse]
├── crag.py           # CRAG: retrieval evaluator, refinement, Wikipedia fallback
├── graphrag.py       # GraphRAG: knowledge graph, Leiden communities, local and global search
├── ragas_eval.py     # RAGAS metrics with an LLM judge or an offline judge
├── retrieval.py      # Indexing and retrieval (from Session 10)
├── kb.py             # Knowledge base and test sets (from Session 10)
├── chunking.py       # Chunking (from Session 10)
├── embeddings.py     # Embedding models + LSA fallback (from Session 10)
├── vectorstore.py    # Vector store (from Session 10)
├── llm.py            # LLM client and extractive generator (from Session 10)
├── textutil.py       # Stopwords, content words, sentence splitting
├── requirements.txt  # Python dependencies
├── data/             # Same data as Session 10's lab, including qa.json
└── docs/             # Images used in this README
```

## Running locally

Requires Python 3.10 or newer.

```bash
git clone https://github.com/111202214411-ux/Information-Retrieval-System.git
cd Information-Retrieval-System/WEEK-11-ADVANCED-RAG-LAB
pip install -r requirements.txt
streamlit run app.py
```

The app opens in your browser at `http://localhost:8501`.

## Deploying to Streamlit Community Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io), choose **Create app**, and select this repository.
2. Set **Main file path** to `WEEK-11-ADVANCED-RAG-LAB/app.py`.
3. Optional: under **Advanced settings → Secrets**, paste the `[llm]` block above.
4. Click **Deploy**.

The app updates automatically whenever changes are pushed to GitHub.

## Limitations

- **The offline critics are heuristics.** Word coverage cannot tell a question about a book's year of
  publication from one about a year in its story, and a question whose only content word is a number
  (*12 dikali 12*) "matches" any passage with that number: CRAG judges it Correct.
- **Title detection is rule-based.** A title is recognized after *novel, buku, komik, manga* or *karya* when it
  is capitalized; a title written in lowercase, or without one of these words, is not.
- **The graph covers the catalog only**, not the full texts, so GraphRAG cannot answer questions about passages.
- **LLM judges are not free of errors either**, and free tiers have rate limits: an LLM-judged comparison on many
  questions can take minutes.
- **Wikipedia** is the only web source, and the app cannot check whether a page is about the same book.

## References

- Asai, A., Wu, Z., Wang, Y., Sil, A., & Hajishirzi, H. (2024). Self-RAG: Learning to Retrieve, Generate, and
  Critique through Self-Reflection. *ICLR 2024*.
- Yan, S.-Q., Gu, J.-C., Zhu, Y., & Ling, Z.-H. (2024). Corrective Retrieval Augmented Generation. arXiv:2401.15884.
- Edge, D., et al. (2024). From Local to Global: A Graph RAG Approach to Query-Focused Summarization.
  arXiv:2404.16130. Code: [github.com/microsoft/graphrag](https://github.com/microsoft/graphrag).
- Traag, V. A., Waltman, L., & van Eck, N. J. (2019). From Louvain to Leiden: guaranteeing well-connected
  communities. *Scientific Reports*, 9, 5233.
- Es, S., James, J., Espinosa-Anke, L., & Schockaert, S. (2024). RAGAS: Automated Evaluation of Retrieval
  Augmented Generation. *EACL 2024 (System Demonstrations)*.
- Gao, Y., et al. (2024). Modular RAG: Transforming RAG Systems into LEGO-like Reconfigurable Frameworks.
  arXiv:2407.21059.
- Lecture slides, Session 11: RAG II, Self-RAG, CRAG & GraphRAG, STKI Lecturer Team, Faculty of Computer
  Science, Universitas Dian Nuswantoro.

---

Built by **Rizqi Aditya**, Informatics Engineering, Universitas Dian Nuswantoro,
for the Information Retrieval Systems course.
