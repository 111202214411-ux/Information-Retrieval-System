# 🔍 Information Retrieval System

Coursework repository for the **Information Retrieval Systems** course
(*Sistem Temu Kembali Informasi*, STKI) at Universitas Dian Nuswantoro. It holds two kinds of work:

- **[`PRODUCT/`](PRODUCT/)**: the course's main project, *Bookshelf*, an ebook web app built around
  search: by title, by author, and by describing a story you remember.
- **`WEEK-01` to `WEEK-11`**: weekly progress. Each session of the course has its own
  interactive lab that puts that week's lecture material into practice.

Every weekly lab is written in Python with Streamlit, runs on its own, and has a live demo and a
detailed README of its own. The product is a full web app (FastAPI + vanilla JavaScript).

## Table of contents

- [Repository structure](#repository-structure)
- [Product: Bookshelf](#product-bookshelf)
- [Weekly progress](#weekly-progress)
- [Learning path](#learning-path)
- [Tech stack](#tech-stack)
- [Running a project locally](#running-a-project-locally)
- [Deploying to Streamlit Community Cloud](#deploying-to-streamlit-community-cloud)
- [References](#references)

---

## Repository structure

```
.
├── PRODUCT/                         # Main project: Bookshelf, ebook web app with title & story search
├── WEEK-01-MINI-SEARCH-ENGINE/       # Session 1: Introduction to IR
├── WEEK-02-PREPROCESSING-LAB/        # Session 2: Document preprocessing
├── WEEK-03-BOOLEAN-EMBEDDINGS-LAB/   # Session 3: Boolean retrieval & word embeddings
├── WEEK-04-VECTOR-SPACE-LAB/         # Session 4: Vector space model & dense retrieval
├── WEEK-05-TERM-WEIGHTING-LAB/       # Session 5: Term weighting & learned sparse retrieval
├── WEEK-06-SEARCH-ENGINE-LAB/        # Session 6: Search engine architecture & hybrid search
├── WEEK-07-IR-EVALUATION-LAB/        # Session 7: Evaluating IR models
├── WEEK-08-TEXT-CLASSIFICATION-LAB/  # Session 8: Text classification (Naive Bayes, KNN, transformers)
├── WEEK-09-TOPIC-MODELING-LAB/       # Session 9: Document clustering & neural topic modeling
├── WEEK-10-RAG-PIPELINE-LAB/        # Session 10: RAG I, foundations & the standard pipeline
└── WEEK-11-ADVANCED-RAG-LAB/        # Session 11: RAG II, Self-RAG, CRAG & GraphRAG
```

Each weekly folder follows the same layout:

| Item | Contents |
|---|---|
| `app.py` (or `pencarian_buku.py`) | Streamlit app (user interface) |
| Other `.py` files | Retrieval logic, kept separate from the interface |
| `data/` | Collections, datasets, stopword lists, or pretrained vectors used by the app |
| `docs/` | Screenshots used in the README |
| `requirements.txt` | Python dependencies |
| `README.md` | Full documentation: features, how it works, worked examples, limitations |

## Product: Bookshelf

📚 **[`PRODUCT/`](PRODUCT/)** · runs locally (FastAPI), see [Running a project locally](#running-a-project-locally)

An ebook web app for Indonesian and world literature, novels and comics, built around three kinds of retrieval.
Its full documentation is in [`PRODUCT/README.md`](PRODUCT/README.md).

![Bookshelf home page](PRODUCT/docs/home.png)

- **Title & author search as you type**: Vector Space Model (TF-IDF + cosine similarity) with partial-word
  matching, Indonesian stemming, and typo-tolerant author lookup.
- **"Remember the story, forgot the title?"**: describe what you remember (*umat manusia melawan raksasa*,
  "humanity fighting giants") and the matching books appear, with the matched words shown as the reason.
  Synopses, keywords, synonyms, and the **full text of public-domain books** are indexed (Indonesian classics
  and the full English text of the 15 world classics, plus an Indonesian plot summary per scene for them), so a
  scene the synopsis never mentions still finds its book (*croquet with flamingos* → *Alice in Wonderland*);
  the same search works in **12 languages** (BM25 per language with script-aware tokenization).
- **Evaluated**: 58 test queries per language (`data/uji_cerita.json` and `i18n/buku/<lang>.txt`);
  P@1 = 1.00 and MRR = 1.000 in all 12 languages.
- **Read in the browser**: EPUB, PDF, and comic (CBZ) reader with themes, highlights, bookmarks, read-aloud,
  KBBI / Wiktionary lookups, and on-device translation of book content (desktop Chrome / Edge).
- **75 books**, including **39 readable public-domain titles**: 7 Indonesian classics from Wikisource and
  32 world classics from Standard Ebooks (*Alice in Wonderland*, *Sherlock Holmes*, *Dracula*, *Anna Karenina*,
  *Les Misérables*, *Moby-Dick*, *The Great Gatsby*, *The Odyssey*, …) with their covers. Every creator, including translators,
  illustrators, and cover painters, died more than 70 years ago.
- **Accounts & sync** (reading progress, shelf, highlights), an **admin** page with aggregate-only usage
  monitoring, an OPDS catalog, a PWA, and the whole interface in **12 languages** (incl. right-to-left Arabic).

| Story search | World literature shelf |
|---|---|
| ![Story search](PRODUCT/docs/story-search.png) | ![World literature](PRODUCT/docs/world-literature.png) |
| **Book details** | **Reader** |
| ![Book details](PRODUCT/docs/book-details.png) | ![Reader](PRODUCT/docs/reader.png) |

![Bookshelf in Japanese](PRODUCT/docs/japanese.png)

*The whole interface is available in 12 languages; above: Japanese.*

**Run it locally** (Python 3.10 or newer):

```bash
git clone https://github.com/111202214411-ux/Information-Retrieval-System.git
cd Information-Retrieval-System/PRODUCT
pip install -r requirements.txt
python run.py
```

Then open `https://127.0.0.1:8443` (Bookshelf serves HTTPS only; there is no HTTP address). The database is created and filled
from `data/books.json` on first start. Bookshelf creates its own HTTPS certificate; to avoid the browser warning,
run `mkcert -install` once (see [HTTPS](PRODUCT/README.md#https)). To open it from any phone or network (mobile data, any Wi-Fi), see
[Public access](PRODUCT/README.md#public-access-any-network-any-device).

| Folder / file | Contents |
|---|---|
| `app/` | FastAPI server: routers, database models (SQLModel/SQLite), services |
| `app/ir/` | Retrieval: `ir.py` (TF-IDF title search), `cerita.py` (story search), `isi.py` (full-text), `multibahasa.py` (11 more languages), `semantik.py` (optional embeddings) |
| `static/` | Web interface (HTML, CSS, JavaScript), reader, PWA files |
| `data/` | `books.json` catalog, public-domain EPUBs and covers, synonyms, test queries |
| `i18n/` | Interface translations and per-language synopses/keywords |
| `scripts/` | Data preparation, evaluation, translation build |
| `tests/` | 136 automated tests (API, search evaluation, and real-browser tests with Playwright) |

**Technical overview** (details in [`PRODUCT/README.md` → Technical overview](PRODUCT/README.md#technical-overview)):

| Layer | What it uses |
|---|---|
| Server | Python 3.10+, FastAPI + Uvicorn, SQLModel on SQLite (`data/bookshelf.db`, created on first start, never committed) |
| Interface | Plain HTML, CSS, and JavaScript (no build step); epub.js, PDF.js, and JSZip for the reader; a service worker for offline reading |
| Title search | Vector Space Model: tokenizing, stopword removal, dictionary-checked Nazief–Adriani stemming, inverted index, TF-IDF `tf × log10(N/df)`, cosine similarity |
| Story search | TF-IDF over synopses + keywords with synonym expansion and coverage/phrase bonuses (Indonesian); BM25 `k1 = 1.2, b = 0.75` per language (11 more languages); passage index over the full text of public-domain EPUBs; optional embeddings fused with Reciprocal Rank Fusion |
| Evaluation | P@1, P@3, MRR on 58 queries per language, plus 36 scene queries answered only by the book text |
| Security | HTTPS only (`run.py`: certificate from mkcert or a local CA; no HTTP port, plain-HTTP requests refused), scrypt password hashes, hashed session tokens in `HttpOnly` cookies (`Secure` over HTTPS), JSON-only write endpoints, sign-in rate limiting, recovery codes on request (24 h, single use), admin page reachable only from the server computer |

## Weekly progress

One lab per session. Each one builds on the previous weeks: from a first mini search engine to a
full search engine and its evaluation, then on to classifying and clustering text, and finally to
retrieval-augmented generation over the Bookshelf collection.

| Week | Lab | Lecture topic | What it covers | Demo |
|:---:|---|---|---|:---:|
| 1 | [📇 Retrieval Catalog](WEEK-01-MINI-SEARCH-ENGINE/) | Introduction to Information Retrieval | Mini search engine for a book catalog with three models (Boolean, TF-IDF + cosine, BM25); shows query preprocessing, inverted index lookup, and scoring | [Open](https://information-retrieval-system-buarthmnsprgv8jsopqeyj.streamlit.app/) |
| 2 | [🧪 Preprocessing Lab](WEEK-02-PREPROCESSING-LAB/) | Document Preprocessing | Cleaning, case folding, tokenization, stopword removal, phrase detection, and stemming step by step; rule-based stemming vs subword tokenization (BPE, WordPiece) | [Open](https://information-retrieval-system-cbawtj5ugmwviue6x6vdck.streamlit.app/) |
| 3 | [🧮 Boolean & Embeddings Lab](WEEK-03-BOOLEAN-EMBEDDINGS-LAB/) | Boolean Retrieval & Word Embeddings | `AND` / `OR` / `NOT` queries on an incidence matrix and an inverted index; GloVe similarity, nearest neighbors, and analogies; Boolean vs TF-IDF vs embeddings | [Open](https://information-retrieval-system-auquwfczyfcqefsx9zsswd.streamlit.app/) |
| 4 | [🧭 Vector Space Lab](WEEK-04-VECTOR-SPACE-LAB/) | Vector Space Model & Dense Retrieval | TF-IDF and cosine similarity number by number; cosine vs Euclidean; k-means clustering; bi-encoder (`all-MiniLM-L6-v2`) and hybrid retrieval | [Open](https://information-retrieval-system-zsyt6y9as8avtwp6yqvzhs.streamlit.app/) |
| 5 | [⚖️ Term Weighting Lab](WEEK-05-TERM-WEIGHTING-LAB/) | Term Weighting & Learned Sparse Retrieval | TF variants, BM25 term by term (effect of `k₁` and `b`), SPLADE, and BM25 + dense hybrid evaluated with P@5 and P@10 | [Open](https://information-retrieval-system-hw9efj5j3svrr6leg6tsc3.streamlit.app/) |
| 6 | [🔎 Search Engine Lab](WEEK-06-SEARCH-ENGINE-LAB/) | Search Engine Architecture & Hybrid Search | Full pipeline on a simulated web of 37 pages: crawling, deduplication, indexing, query understanding, BM25 + dense fusion, reranking, ColBERT late interaction, and vector database indexes | [Open](https://information-retrieval-system-rehkasxssv8n4rqpgfuxvf.streamlit.app/) |
| 7 | [📏 IR Evaluation Lab](WEEK-07-IR-EVALUATION-LAB/) | Evaluating IR Models: Classic & Modern Metrics | Precision, recall, F1, P@k, R@k, AP, MAP, MRR, nDCG on a TREC-style collection; significance tests; Cohen's κ; BEIR-style comparison and RAGAS-style RAG metrics | [Open](https://information-retrieval-system-u6tncmm72xpp7qpdq6bnyb.streamlit.app/) |
| 8 | [🏷️ Text Classification Lab](WEEK-08-TEXT-CLASSIFICATION-LAB/) | Text Classification with Naive Bayes, KNN & Transformers | Naive Bayes and KNN worked out by hand; the course notebook's sentiment experiment on 903 Indonesian COVID-19 tweets reproduced; sentence-transformer embeddings and SetFit few-shot learning; classify your own tweet with every model | [Open](https://information-retrieval-system-iwq68ujvvjeuch9nrc4mrr.streamlit.app/) |
| 9 | [🧭 Topic Modeling Lab](WEEK-09-TOPIC-MODELING-LAB/) | Document Clustering & Neural Topic Modeling | K-Means one iteration at a time; choosing K (elbow, silhouette); LDA; BERTopic step by step (embeddings → UMAP → HDBSCAN → c-TF-IDF by hand); all methods compared with coherence, diversity, ARI, and NMI | [Open](https://information-retrieval-system-2ck5rpxf6tkwe64jxsfbwg.streamlit.app/) |
| 10 | [📚 RAG Pipeline Lab](WEEK-10-RAG-PIPELINE-LAB/) | RAG I: Foundations & the Standard Pipeline | RAG over the Bookshelf collection (58 catalog cards, plot summaries, 9 public-domain novels): five chunking strategies (recursive = LangChain's, tested), multilingual embeddings, a Chroma-style vector store, prompt and LLM answer (Groq/Gemini, or extractive without a key), the RAG scoring formula, RAPTOR and FLARE | [Open](https://information-retrieval-system-6vghbma2jwxoaeutnbypwv.streamlit.app/) |
| 11 | [🛠️ Advanced RAG Lab](WEEK-11-ADVANCED-RAG-LAB/) | RAG II: Self-RAG, CRAG & GraphRAG | The five limits of standard RAG on real questions; Self-RAG reflection tokens; CRAG evaluator with a Wikipedia fallback; GraphRAG knowledge graph with Leiden communities, local and global search; RAGAS metrics and a comparison of all patterns | [Open](https://information-retrieval-system-nnf5vds3xdatbeujksvxmg.streamlit.app/) |

## Learning path

```
Week 1  Mini search engine ──► the big picture: index, query, ranking
Week 2  Preprocessing       ──► how raw text becomes index terms
Week 3  Boolean & embeddings──► exact match vs meaning
Week 4  Vector space        ──► sparse, dense, and hybrid ranking
Week 5  Term weighting      ──► TF-IDF, BM25, SPLADE
Week 6  Search engine       ──► everything combined into one system
Week 7  Evaluation          ──► measuring how good a system is
Week 8  Classification      ──► sorting documents into known classes
Week 9  Topic modeling      ──► finding groups and topics without labels
Week 10 RAG pipeline        ──► retrieval feeds an LLM: chunk, embed, retrieve, generate
Week 11 Advanced RAG        ──► when to retrieve, checking what was retrieved, graphs, evaluation
                                    │
                                    ▼
PRODUCT  Bookshelf          ──► the concepts applied to a real search app
```

## Tech stack

| Tool | Used for |
|---|---|
| [Python](https://www.python.org/) 3.10+ | All projects |
| [Streamlit](https://streamlit.io/) | User interface and deployment |
| pandas, NumPy, Altair | Tables, computation, and charts |
| scikit-learn | Naive Bayes, KNN, K-Means, LDA, evaluation metrics, and RAPTOR's clustering (Week 8 to 10) |
| PySastrawi, NLTK, simplemma | Indonesian and English stemming, stopwords, lemmatization (Week 2, 4, 8) |
| Hugging Face `tokenizers` | BPE and WordPiece subword tokenization (Week 2) |
| GloVe (50d) | Pretrained word embeddings (Week 3 to 7) |
| `sentence-transformers`, `transformers` | Dense retrieval, SPLADE, SetFit, and BERTopic embeddings (Week 4 to 9) |
| `umap-learn` | Dimensionality reduction for BERTopic (Week 9) |
| multilingual-e5, LangChain, ChromaDB | RAG embeddings, and the lecture's LangChain + Chroma pipeline (Week 10) |
| Groq / Gemini API (optional) | LLM generation, critics, and RAGAS judge for the RAG labs (Week 10, 11) |
| `networkx`, `igraph`, `leidenalg` | Knowledge graph and Leiden communities for GraphRAG (Week 11) |

## Running a project locally

Requires Python 3.10 or newer. Pick a folder, install its dependencies, and run its app:

```bash
git clone https://github.com/111202214411-ux/Information-Retrieval-System.git
cd Information-Retrieval-System/WEEK-01-MINI-SEARCH-ENGINE   # or any other folder
pip install -r requirements.txt
streamlit run app.py
```

Streamlit opens the lab in your browser automatically.

For the product (FastAPI, not Streamlit):

```bash
git clone https://github.com/111202214411-ux/Information-Retrieval-System.git
cd Information-Retrieval-System/PRODUCT
pip install -r requirements.txt
python run.py
```

Then open `https://127.0.0.1:8443` (Bookshelf serves HTTPS only; there is no HTTP address). The database is created and filled
from `data/books.json` on first start. Bookshelf creates its own HTTPS certificate; to avoid the browser warning,
run `mkcert -install` once (see [HTTPS](PRODUCT/README.md#https)). To open it from any phone or network (mobile data, any Wi-Fi), see
[Public access](PRODUCT/README.md#public-access-any-network-any-device).

## Deploying to Streamlit Community Cloud

Every weekly lab is deployed as a separate app from this same repository (the product is a FastAPI app,
so it is not deployed on Streamlit Cloud):

1. Go to [share.streamlit.io](https://share.streamlit.io) and choose **Create app**.
2. Select this repository and the `main` branch.
3. Set **Main file path** to the app inside the folder, for example
   `WEEK-01-MINI-SEARCH-ENGINE/app.py`, then click **Deploy**.

Streamlit installs the `requirements.txt` from the same folder as the main file.
Apps update automatically whenever changes are pushed to GitHub. The RAG labs (Week 10 and 11) also work
without an LLM; to use one, add a free Groq or Gemini key under the app's **Settings → Secrets**
(see their READMEs).

## References

- Manning, C. D., Raghavan, P., & Schütze, H. (2008). *Introduction to Information Retrieval*.
  Cambridge University Press.
- Croft, W. B., Metzler, D., & Strohman, T. (2010). *Search Engines: Information Retrieval in
  Practice*. Addison-Wesley.
- Lecture slides, Sessions 1 to 11, STKI Lecturer Team, Faculty of Computer Science,
  Universitas Dian Nuswantoro.

Each folder's README lists the references specific to that week.

---

Built by **Rizqi Aditya**, Informatics Engineering, Universitas Dian Nuswantoro,
for the Information Retrieval Systems course.
