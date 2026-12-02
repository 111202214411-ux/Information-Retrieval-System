# 📚 RAG Pipeline Lab: Chunking, Embeddings, Vector Store & Generation

An interactive lab for **Retrieval-Augmented Generation (RAG)**, built with Python and Streamlit. The
knowledge base is the **Bookshelf collection** from this repository's product: the catalog cards of 58 books,
scene-by-scene plot summaries, and the full text of 9 public-domain novels. The lab walks through the standard
pipeline one step at a time (**chunking → embedding → vector store → retrieval → prompt → LLM**), compares five
chunking strategies and several embedding models, computes the lecture's RAG scoring formula, and runs the two
early RAG variants from the lecture, **RAPTOR** and **FLARE**.

This project was built for **Session 10: RAG I, Foundations & the Standard Pipeline** of the **Information
Retrieval Systems** course (*Sistem Temu Kembali Informasi*, STKI).

🔗 **Live demo:** https://information-retrieval-system-6vghbma2jwxoaeutnbypwv.streamlit.app/

## View

The full interface: the knowledge base, chunking, embedding and LLM settings in the sidebar, and the *RAG
pipeline* tab answering *Siapa pengarang novel Laskar Pelangi?* with the indexing and online phases of the
pipeline, the answer, and the top-k context.

![RAG Pipeline Lab view](docs/app-view.png)

## Table of contents

- [View](#view)
- [Features](#features)
- [Screenshots](#screenshots)
- [The knowledge base](#the-knowledge-base)
- [How it works](#how-it-works)
- [Worked example](#worked-example)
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

- **The whole pipeline, step by step.** For any question: the indexing phase (documents, chunks, embedding
  model, vector store) and the online phase (query embedding, similarity search, top-k context, prompt, answer),
  with the top-k table (cosine, distance, P(d|q)), every retrieved chunk, the query vector, and the exact prompt
  sent to the LLM.
- **With and without retrieval.** With an API key, the same question is also sent to the LLM *without* context,
  to show what RAG adds: grounded answers with sources instead of whatever the model memorized.
- **Five chunking strategies.** Fixed size in characters, fixed size in tokens, LangChain's recursive splitter
  (re-implemented and tested to give **exactly** the same chunks), whole sentences, and semantic chunking
  (embedding breakpoints). A comparison table, the first chunks with the **overlap highlighted**, a length
  histogram, and the cosine-distance curve with the semantic breakpoints.
- **Embeddings and the vector store.** A 2-D map of every chunk with the query and its top-k, the 10 nearest
  chunks, and a Chroma-style `query()` call. A comparison of embedding models on the test queries.
- **RAG scoring.** The lecture's formula P(answer|query) = Σ P(answer|query, d) · P(d|query), computed with the
  sentences of the retrieved chunks as candidate answers. Also: what temperature does to the choice, and how much
  of a 4K–128K context window the prompt uses.
- **RAPTOR.** Clusters the leaves (catalog cards or the chunks of one novel) with a Gaussian Mixture, writes a
  summary per cluster (LLM or extractive), clusters the summaries again, and compares flat retrieval with
  retrieval over the whole tree.
- **FLARE.** With an LLM: writes the answer one sentence at a time, measures the confidence of each draft
  (token probabilities, or support in the context when the API has no log-probabilities), and retrieves again
  when it is unsure.
- **Evaluation.** Hit@1/3/5/10 and MRR on three test sets (58 story descriptions, 21 scene queries, 21 questions),
  per-query ranks, and a chunking experiment that rebuilds the index for several settings.
- **LangChain & Chroma.** [`langchain_chroma_rag.py`](langchain_chroma_rag.py) runs the lecture's code
  (`RecursiveCharacterTextSplitter`, `HuggingFaceEmbeddings`, `Chroma`) on the same collection.
- **Works without an API key.** Answers are then **extractive** (the best sentences of the context, with their
  source numbers). Works offline too: if a sentence-transformer cannot be downloaded, the app says so and uses LSA.

## Screenshots

The screenshots use the offline **LSA** embeddings and **extractive** answers, because the environment where
they were taken can neither download the sentence-transformer models nor reach an LLM API. In the deployed app,
multilingual-e5-small replaces LSA (and finds English text for Indonesian questions, which LSA cannot), and with
an API key the answers are written by the LLM.

**Chunking**: the five strategies on the first 12,000 characters of *The Time Machine*, and the recursive
splitter's chunks with the overlap highlighted.

![Chunking](docs/chunking.png)

**Embeddings & vector store**: every chunk on two principal components, the query (cross) and its top-k.

![Embeddings and vector store](docs/embeddings.png)

**RAG scoring**: P(d|q) over the top-k, then P(a|q) summed over the chunks, temperature, and the context window.

![RAG scoring](docs/rag-scoring.png)

**RAPTOR**: the tree over the 58 catalog cards, and flat retrieval against the collapsed tree.

![RAPTOR](docs/raptor.png)

**Evaluation**: the three test sets and the chunking experiment.

![Evaluation](docs/evaluation.png)

## The knowledge base

All sources come from the Bookshelf product in this repository ([`PRODUCT/data/`](../PRODUCT/data)).

| Source | Documents | Language | Size | Chunked? |
|---|---:|---|---:|---|
| Catalog cards ([`books.json`](data/books.json)) | 58 | Indonesian | 400–700 characters each | No by default: each card is one chunk |
| Plot summaries ([`alur.json`](data/alur.json)) | 15 | Indonesian | 1–3K characters each | Yes |
| Full texts ([`data/texts/`](data/texts)) | 9 | 4 English, 5 Indonesian | 32K–420K characters each | Yes |

A **catalog card** is the book's record written out as text: title, author, type and genres, subgenres, year,
publisher, series, synopsis, keywords and mood. The **full texts** are public-domain novels that Bookshelf lets
readers read: *Alice's Adventures in Wonderland*, *The Strange Case of Dr. Jekyll and Mr. Hyde*, *The Time
Machine*, *Frankenstein*, *Azab dan Sengsara*, *Memutuskan Pertalian*, *Student Hidjo* (chapters I–IV),
*Tjerita Si Umbut Muda* and *Zonder Lentera*. Front matter, licences and contributor lists were removed; the
story text is unchanged (old spellings such as *Zonder Lentera*'s *oe* and *dj* included). By default five of
them are indexed, giving 1,604 chunks; all nine can be switched on in the sidebar.

Three test sets, all with a known correct book:

| Test set | Queries | Example | Source |
|---|---:|---|---|
| Story | 58 | *umat manusia melawan raksasa* → Attack on Titan | Bookshelf's "search by story" tests |
| Scene | 21 | *croquet with flamingos* → Alice's Adventures in Wonderland | Bookshelf's tests for things that are not in the synopsis |
| QA ([`qa.json`](data/qa.json)) | 24 | *Ke kota mana Guru Kasim dipindahkan setelah naik pangkat?* → Pontianak | written for these labs; every ground truth checked against the data |

The QA set has six kinds of questions: catalog (one card answers it), full text (a passage answers it), multi
(needs several books), global (about the whole collection), outside (the book is not in the collection) and
general (needs no retrieval). Session 11's lab uses the same set.

## How it works

```mermaid
flowchart LR
    subgraph Indexing["Indexing phase (offline)"]
        D["Documents<br/>cards, plots, full texts"] --> C["Chunking"] --> E["Embedding model"] --> V["Vector store"]
    end
    subgraph Online["Retrieval & generation phase (online)"]
        Q["User query"] --> QE["Query embedding"] --> S["Similarity search"] --> K["Top-k context"] --> P["Prompt"] --> L["LLM"] --> A["Answer"]
    end
    V --> S
```

**1. Chunking** ([`chunking.py`](chunking.py)). The recursive splitter follows LangChain's
`RecursiveCharacterTextSplitter` line by line: find the first separator that occurs (paragraph `\n\n`, line `\n`,
word ` `, character), split on it, split again any piece that is still too long with the next separator, then
merge neighbouring pieces back up to `chunk_size`, keeping up to `chunk_overlap` characters of the previous chunk.
[`tests/test_chunking.py`](tests/test_chunking.py) checks on 76 documents and 12 settings that the chunks *and*
their start offsets are identical to LangChain's. Semantic chunking embeds every sentence together with its
neighbours and cuts where the cosine distance to the next sentence is above a percentile (LangChain's
`SemanticChunker`).

**2. Embedding** ([`embeddings.py`](embeddings.py)). sentence-transformers with normalized vectors, so the dot
product is the cosine. multilingual-e5-small expects `query: ` before a question and `passage: ` before a chunk.

| Model | Languages | Dimensions | Note |
|---|---|---:|---|
| multilingual-e5-small (default) | ~100, incl. Indonesian | 384 | the lecture's multilingual-e5, small size |
| paraphrase-multilingual-MiniLM-L12-v2 | 50+, incl. Indonesian | 384 | |
| all-MiniLM-L6-v2 | English | 384 | the model in the lecture's code |
| LSA (offline) | any | 256 | TF-IDF + truncated SVD fitted on the chunks; matches words, not meaning |

**3. Vector store** ([`vectorstore.py`](vectorstore.py)). Same interface as a Chroma collection
(`add(ids, documents, metadatas)`, `query(query_texts, n_results, where)`), with exact search over the matrix.

```
score(q, d) = cosine(Encode(q), Encode(d))          distance = 1 − score
P(d | q)    = exp(score(q, d) / τ) / Σ_{d' ∈ top-k} exp(score(q, d') / τ)
```

**4. Augment and generate** ([`llm.py`](llm.py)). The top-k chunks are numbered and put in the prompt:

```
Anda adalah pustakawan untuk koleksi buku Bookshelf.
Jawab pertanyaan HANYA berdasarkan konteks di bawah. Jika jawabannya tidak ada di konteks, katakan bahwa
Anda tidak menemukannya di koleksi. Tulis nomor sumber yang Anda pakai, misalnya [1].
Jawab dalam bahasa yang sama dengan pertanyaan, singkat dan jelas.

Konteks:
[1] (The Time Machine · catalog card)
Judul: The Time Machine …
[2] …

Pertanyaan: {question}
Jawaban:
```

The LLM is any OpenAI-compatible chat completions API (Groq and Gemini have free tiers). Without a key, the
extractive generator scores every sentence of the context with
`cosine(question, sentence) + 0.5 · (share of the question's content words in the sentence or its book title)`
and returns the best two.

**5. RAPTOR** ([`rag.py`](rag.py)). Leaves → PCA to 5 dimensions → Gaussian Mixture with the number of clusters
chosen by BIC → soft assignment (a leaf joins every cluster with probability > 0.1) → one summary per cluster →
embed the summaries and repeat. Retrieval ranks all nodes of all levels together (the paper's "collapsed tree").

**6. FLARE** ([`rag.py`](rag.py)). Retrieve with the question, then loop: ask the LLM for only the next sentence;
if the lowest token probability in it is below θ, remove the unsure tokens, use the rest (with the question) as a
new query, and regenerate the sentence with the new context.

## Worked example

*Ke tahun berapa penjelajah waktu pergi dalam The Time Machine?* (ground truth: 802,701), LSA embeddings,
recursive 800/100, k = 4, τ = 0.05:

| d | Chunk | cosine | P(d\|q) |
|---|---|---:|---:|
| [1] | The Time Machine · catalog card | 0.451 | 0.611 |
| [2] | The Time Machine · plot summary | 0.406 | 0.247 |
| [3] | Azab dan Sengsara · full text | 0.362 | 0.103 |
| [4] | Azab dan Sengsara · full text | 0.314 | 0.040 |

P(d|q) for [1] is exp(0.451/0.05) / Σ exp(score/0.05) = 0.611: with τ = 0.05 a cosine 0.045 higher makes a chunk
2.5 times more likely. Chunks [3] and [4] only share the word *waktu* (time) with the question.

Then P(a|q) = Σ_d P(a|q, d) · P(d|q) over the sentences of the four chunks:

| Candidate answer (sentence) | cos(q, a) | P(a\|q) |
|---|---:|---:|
| The Time Machine — Tahun terbit: 1895 · Penerbit: William Heinemann | 0.608 | 0.250 |
| Mesin waktunya hilang, diseret ke dalam alas patung sfinks. | 0.447 | 0.177 |
| The Time Machine — Pengarang: H. G. Wells | 0.585 | 0.156 |
| … | | |
| Seorang penjelajah waktu dari London membangun mesin dan melaju ke tahun **802.701**. | 0.553 | 0.083 |

The correct sentence is in the context (twice: in the card's synopsis and in the plot summary), but the highest
P(a|q) goes to the *year of publication*, because *tahun* (year) matches both. Similarity is not the same as
answering: that is what the generation step (an LLM reading the question) is for. With an API key the LLM
answers 802.701 from source [1].

## Results

Retrieval with the default index (catalog cards, plot summaries, five full texts; recursive 800/100;
1,604 chunks), **LSA** embeddings. A hit is a retrieved chunk from the correct book.

| Test set | Hit@1 | Hit@3 | Hit@5 | Hit@10 | MRR |
|---|---:|---:|---:|---:|---:|
| Story (58) | 0.655 | 0.793 | 0.845 | 0.897 | 0.734 |
| Scene (21) | 0.714 | 0.762 | 0.762 | 0.762 | 0.742 |
| QA (21) | 0.619 | 0.762 | 0.857 | 0.952 | 0.723 |

Chunking experiment, same sources, LSA:

| Setting | Chunks | Scene Hit@1 | Scene Hit@5 | Scene MRR | QA Hit@1 | QA Hit@5 | QA MRR |
|---|---:|---:|---:|---:|---:|---:|---:|
| recursive 300/50 | 4,101 | 0.524 | 0.667 | 0.595 | 0.286 | 0.476 | 0.383 |
| recursive 800/100 | 1,604 | 0.714 | 0.762 | 0.742 | 0.619 | 0.857 | 0.723 |
| recursive 1500/200 | 855 | 0.762 | 0.905 | 0.825 | 0.810 | 0.952 | 0.885 |
| fixed_chars 800/0 | 1,180 | 0.714 | 0.857 | 0.778 | 0.762 | 0.952 | 0.837 |
| fixed_chars 800/100 | 1,333 | 0.714 | 0.810 | 0.758 | 0.857 | 0.952 | 0.900 |
| sentences 800/1 | 1,497 | 0.714 | 0.762 | 0.744 | 0.667 | 0.905 | 0.760 |
| semantic 1500/0 | 1,236 | 0.762 | 0.810 | 0.786 | 0.619 | 0.905 | 0.761 |

- **Small chunks hurt here.** With 300-character chunks the full texts produce 4,101 chunks that compete with
  the 58 catalog cards, and most QA questions are answered by a card. Book-level hits also favour large chunks
  (more words, more chances to match); for the LLM a large chunk means more text to read past, which this
  measure does not see. The best setting depends on the documents and the questions: that is the lecture's
  trade-off.
- **Scene queries** stop improving after Hit@3 with LSA: the English scenes (*croquet with flamingos*) match the
  English full texts, but the Indonesian ones (*kroket dengan flamingo*) can only match the Indonesian plot
  summaries by shared words. A multilingual model matches meaning across languages; run the comparison in the
  app's *Embeddings & vector store* tab to see by how much.
- These are LSA numbers. The deployed app computes the same tables with the selected model.

## Notes on the course material

- **LangChain's default separators are paragraph, line, word, character**, not sentence. The slide's
  "paragraph → sentence → character" needs `separators=["\n\n", "\n", ". ", " ", ""]`; the sidebar's
  *Add a sentence level* does that.
- **Chroma's default distance is squared L2**, not cosine. With normalized embeddings it ranks the same
  (‖a − b‖² = 2 − 2·cos), but the numbers differ; `collection_metadata={"hnsw:space": "cosine"}` (used in
  `langchain_chroma_rag.py`) returns cosine distances.
- **P(d | query) is a distribution**, so the retrieval scores have to be normalized over the top-k. RAG
  (Lewis et al., 2020) uses exp(inner product); with cosines between −1 and 1 a temperature τ is needed, or every
  document gets almost the same probability.
- **`langchain_community.vectorstores.Chroma` and `langchain_community.embeddings.HuggingFaceEmbeddings`** in the
  slide's code are deprecated; current LangChain uses the `langchain-chroma` and `langchain-huggingface` packages.
  `langchain_chroma_rag.py` uses those.
- **multilingual-e5 needs prefixes** (`query: ` and `passage: `). Without them it still works, but worse.

## Setting up the LLM

Without a key the app works with extractive answers. For generated answers, get a free key from
[Groq](https://console.groq.com/keys) or [Google AI Studio](https://aistudio.google.com/apikey) and either paste
it in the sidebar (only for that session) or, on Streamlit Community Cloud, add it under **App settings →
Secrets**:

```toml
[llm]
provider = "Groq"                 # or "Gemini", or "OpenAI-compatible" (then also set base_url)
api_key = "gsk_..."
model = "openai/gpt-oss-20b"      # optional; Gemini default: gemini-3.8-flash
# base_url = "https://.../v1"     # only for "OpenAI-compatible"
```

Locally, the same goes into `.streamlit/secrets.toml` (do not commit it). Model names change: if the provider
reports an unknown model, set `model` to one from its current model list.

## Project structure

```
WEEK-10-RAG-PIPELINE-LAB/
├── app.py                      # Streamlit app (user interface)
├── kb.py                       # Knowledge base: catalog cards, plot summaries, full texts, test sets
├── chunking.py                 # Five chunking strategies (recursive = LangChain's algorithm)
├── embeddings.py               # sentence-transformers models + LSA fallback
├── vectorstore.py              # In-memory vector store with a ChromaDB-style interface
├── llm.py                      # OpenAI-compatible LLM client, prompt, extractive generator
├── rag.py                      # Indexing, retrieval, RAG scoring, RAPTOR, FLARE, evaluation
├── textutil.py                 # Stopwords and sentence splitting
├── langchain_chroma_rag.py     # The lecture's LangChain + Chroma pipeline on the same collection
├── requirements.txt            # Python dependencies of the app
├── requirements-langchain.txt  # Extra dependencies for langchain_chroma_rag.py
├── tests/test_chunking.py      # Checks chunking.recursive against LangChain
├── data/
│   ├── books.json              # 58 catalog records (from PRODUCT/data)
│   ├── alur.json               # Plot summaries of 15 foreign books (from PRODUCT/data)
│   ├── texts/                  # Full texts of 9 public-domain books + index.json
│   ├── retrieval_queries.json  # Story (58) and scene (21) test queries
│   └── qa.json                 # 24 questions with ground truths
└── docs/                       # Images used in this README
```

None of the modules except `app.py` depend on Streamlit, so they can be used from the terminal:

```bash
python -c "import rag, embeddings as E; enc,_ = E.load('LSA (offline)'); s, c = rag.build_store(rag.IndexSettings(), enc); print([h['title'] for h in rag.retrieve(s, c, 'robot kucing dari masa depan')])"
```

## Running locally

Requires Python 3.10 or newer.

```bash
git clone https://github.com/111202214411-ux/Information-Retrieval-System.git
cd Information-Retrieval-System/WEEK-10-RAG-PIPELINE-LAB
pip install -r requirements.txt
streamlit run app.py
```

The app opens in your browser at `http://localhost:8501`. The first start downloads multilingual-e5-small
(about 470 MB) and embeds the knowledge base (a minute or two on a laptop CPU).

To run the tests and the LangChain version:

```bash
pip install -r requirements-langchain.txt pytest
pytest tests
python langchain_chroma_rag.py "Siapa pengarang novel Laskar Pelangi?"
```

## Deploying to Streamlit Community Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io), choose **Create app**, and select this repository.
2. Set **Main file path** to `WEEK-10-RAG-PIPELINE-LAB/app.py`.
3. Optional: under **Advanced settings → Secrets**, paste the `[llm]` block from
   [Setting up the LLM](#setting-up-the-llm).
4. Click **Deploy**.

The app updates automatically whenever changes are pushed to GitHub.

## Limitations

- **Free LLM tiers have rate limits.** FLARE and LLM summaries in RAPTOR make several calls in a row; the client
  waits and retries on HTTP 429, but a burst of clicks can still hit the limit.
- **The extractive generator is not an LLM.** It can only copy sentences, so it cannot combine facts from two
  chunks, translate, or say "not found". It shows what retrieval found, not what generation would make of it.
- **FLARE's confidence needs token log-probabilities.** When the provider does not return them, the app uses the
  draft's support in the context instead, which is a different signal.
- **RAPTOR uses PCA instead of UMAP** to avoid another heavy dependency, and builds its tree from at most one
  novel at a time.
- **Book-level evaluation.** A hit means a chunk from the correct book was retrieved, not that the chunk contains
  the answer.
- **Streamlit Community Cloud** has about 2.7 GB of memory: switching between several embedding models in one
  session loads each of them.

## References

- Lewis, P., et al. (2020). Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. *NeurIPS 2020*.
- Sarthi, P., et al. (2024). RAPTOR: Recursive Abstractive Processing for Tree-Organized Retrieval. *ICLR 2024*.
- Jiang, Z., et al. (2023). Active Retrieval Augmented Generation (FLARE). *EMNLP 2023*.
- Wang, L., et al. (2024). Multilingual E5 Text Embeddings: A Technical Report. arXiv:2402.05672.
- Reimers, N., & Gurevych, I. (2019). Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks. *EMNLP 2019*.
- LangChain documentation: `RecursiveCharacterTextSplitter`, `SemanticChunker`; Chroma documentation.
- Lecture slides, Session 10: RAG I, Fondasi & Pipeline Standar, STKI Lecturer Team, Faculty of Computer
  Science, Universitas Dian Nuswantoro.

---

Built by **Rizqi Aditya**, Informatics Engineering, Universitas Dian Nuswantoro,
for the Information Retrieval Systems course.
