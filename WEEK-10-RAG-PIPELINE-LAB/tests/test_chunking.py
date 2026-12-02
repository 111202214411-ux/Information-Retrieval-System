"""Checks that chunking.recursive gives exactly the chunks of LangChain's RecursiveCharacterTextSplitter.

    pip install langchain-text-splitters pytest
    pytest tests
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import chunking as C  # noqa: E402
import kb  # noqa: E402

lc = pytest.importorskip("langchain_text_splitters")

DOCS = kb.load(catalog=True, plots=True, fulltexts=["the-time-machine", "memutuskan-pertalian", "student-hidjo"])
SETTINGS = [(200, 0), (300, 50), (500, 100), (800, 100), (1000, 200), (1500, 150)]


@pytest.mark.parametrize("size,overlap", SETTINGS)
@pytest.mark.parametrize("seps", [C.DEFAULT_SEPARATORS, C.SENTENCE_SEPARATORS])
def test_same_as_langchain(size, overlap, seps):
    ref = lc.RecursiveCharacterTextSplitter(chunk_size=size, chunk_overlap=overlap, separators=seps,
                                            add_start_index=True)
    for d in DOCS:
        ours = C.recursive(d.text, size, overlap, seps)
        theirs = ref.create_documents([d.text])
        assert [c.text for c in ours] == [t.page_content for t in theirs], d.title
        assert [c.start for c in ours] == [t.metadata["start_index"] for t in theirs], d.title


def test_offsets_point_at_the_text():
    d = DOCS[-1]
    for strategy in ["fixed_chars", "fixed_tokens", "recursive", "sentences"]:
        for c in C.split(d.text, strategy, 400, 50 if strategy != "sentences" else 1):
            assert d.text[c.start:c.end] == c.text
