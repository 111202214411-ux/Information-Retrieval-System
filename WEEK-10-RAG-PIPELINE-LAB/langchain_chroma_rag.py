"""
langchain_chroma_rag.py: the lecture's pipeline (LangChain + ChromaDB) on the Bookshelf collection.

    pip install -r requirements-langchain.txt
    python langchain_chroma_rag.py "Siapa pengarang novel Laskar Pelangi?"

The answer step needs an API key for an OpenAI-compatible LLM (Groq by default):
    export LLM_API_KEY=...            # https://console.groq.com/keys
    export LLM_BASE_URL=https://api.groq.com/openai/v1   LLM_MODEL=openai/gpt-oss-20b   (defaults)
Without a key the script stops after retrieval and prints the prompt it would send.
--offline uses a fake embedding (no model download) just to check that the pipeline runs.
"""

import argparse
import os

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

import kb

parser = argparse.ArgumentParser()
parser.add_argument("question", nargs="?", default="Siapa pengarang novel Laskar Pelangi?")
parser.add_argument("-k", type=int, default=4)
parser.add_argument("--offline", action="store_true", help="fake embeddings, no download")
args = parser.parse_args()

# Step 1: Prepare documents (catalog cards, plot summaries, and two full texts)
docs = kb.load(catalog=True, plots=True, fulltexts=["the-time-machine", "memutuskan-pertalian"])

# Step 2: Chunking (catalog cards are short and stay whole)
splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
chunks = []
for d in docs:
    meta = {"title": d.title, "kind": d.kind}
    if d.kind == "catalog":
        chunks.append(Document(page_content=d.text, metadata=meta))
    else:
        chunks += [Document(page_content=t, metadata=meta) for t in splitter.split_text(d.text)]
print(f"{len(docs)} documents -> {len(chunks)} chunks")

# Step 3: Embedding & vector store
if args.offline:
    from langchain_core.embeddings import DeterministicFakeEmbedding
    embeddings = DeterministicFakeEmbedding(size=384)
else:
    from langchain_huggingface import HuggingFaceEmbeddings
    embeddings = HuggingFaceEmbeddings(model_name="intfloat/multilingual-e5-small",
                                       encode_kwargs={"normalize_embeddings": True})
    # multilingual-e5 expects "query: " and "passage: " prefixes
    for c in chunks:
        c.page_content = "passage: " + c.page_content
vectorstore = Chroma.from_documents(chunks, embeddings, collection_name="bookshelf_rag",
                                    collection_metadata={"hnsw:space": "cosine"})

# Step 4: Retrieve
query = args.question if args.offline else "query: " + args.question
results = vectorstore.similarity_search_with_score(query, k=args.k)
for i, (doc, dist) in enumerate(results, 1):
    print(f"[{i}] distance {dist:.3f}  {doc.metadata['title']} ({doc.metadata['kind']})")

# Step 5: Augment and generate
context = "\n\n".join(f"[{i}] ({d.metadata['title']})\n{d.page_content.removeprefix('passage: ')}"
                      for i, (d, _) in enumerate(results, 1))
template = ("Anda adalah pustakawan untuk koleksi buku Bookshelf. Jawab pertanyaan HANYA berdasarkan konteks. "
            "Jika jawabannya tidak ada di konteks, katakan tidak ditemukan. Tulis nomor sumber, misalnya [1].\n\n"
            "Konteks:\n{context}\n\nPertanyaan: {question}\nJawaban:")
prompt = template.format(context=context, question=args.question)

key = os.environ.get("LLM_API_KEY")
if not key:
    print("\nNo LLM_API_KEY set. Prompt that would be sent:\n")
    print(prompt)
else:
    from langchain_openai import ChatOpenAI
    llm = ChatOpenAI(model=os.environ.get("LLM_MODEL", "openai/gpt-oss-20b"), api_key=key, temperature=0,
                     base_url=os.environ.get("LLM_BASE_URL", "https://api.groq.com/openai/v1"))
    print("\nAnswer:", llm.invoke(prompt).content)
