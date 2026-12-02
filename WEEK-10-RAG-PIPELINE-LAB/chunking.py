"""
chunking.py: the chunking strategies from the lecture, written out so every step can be shown.

  fixed_chars     every N characters, with an overlap
  fixed_tokens    every N tokens (here: words), with an overlap
  recursive       split by paragraph -> line -> word -> character until pieces fit, then merge them
                  back up to the chunk size with an overlap. Same algorithm and defaults as
                  LangChain's RecursiveCharacterTextSplitter (keep_separator=True, strip_whitespace=True);
                  tests/test_chunking.py checks that the output is identical. Optionally ". " is
                  added as a sentence level between line and word.
  sentences       pack whole sentences up to the chunk size; the overlap is whole sentences
  semantic        cut where the meaning changes: embed every sentence (with one neighbour on each
                  side), and cut where the cosine distance to the next sentence is above a percentile.
                  The method of LangChain's SemanticChunker.

Every chunk keeps its character offsets in the source, so the app can highlight the overlap.
This module does not depend on Streamlit.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

import numpy as np

STRATEGIES = {
    "recursive": "Recursive splitting (LangChain default)",
    "fixed_chars": "Fixed size: characters",
    "fixed_tokens": "Fixed size: tokens (words)",
    "sentences": "Structure: whole sentences",
    "semantic": "Semantic (embedding breakpoints)",
}
DEFAULT_SEPARATORS = ["\n\n", "\n", " ", ""]                 # LangChain's defaults
SENTENCE_SEPARATORS = ["\n\n", "\n", ". ", " ", ""]          # paragraph -> line -> sentence -> word -> character


@dataclass
class Chunk:
    text: str
    start: int      # offset of the first character in the source text
    end: int        # offset after the last character


# ---------------------------------------------------------------------------
# Fixed size
# ---------------------------------------------------------------------------
def fixed_chars(text: str, size: int, overlap: int) -> list[Chunk]:
    step = max(1, size - overlap)
    out = []
    for s in range(0, len(text), step):
        out.append(Chunk(text[s:s + size], s, min(len(text), s + size)))
        if s + size >= len(text):
            break
    return out


def fixed_tokens(text: str, size: int, overlap: int) -> list[Chunk]:
    """Tokens are words (runs of non-space characters). A real tokenizer gives about 1.3 tokens per
    English word and more for Indonesian; the idea is the same."""
    spans = [m.span() for m in re.finditer(r"\S+", text)]
    step = max(1, size - overlap)
    out = []
    for i in range(0, len(spans), step):
        part = spans[i:i + size]
        s, e = part[0][0], part[-1][1]
        out.append(Chunk(text[s:e], s, e))
        if i + size >= len(spans):
            break
    return out


# ---------------------------------------------------------------------------
# Recursive character splitting (LangChain's algorithm)
# ---------------------------------------------------------------------------
def _split_keep(text: str, separator: str) -> list[str]:
    """re.split that keeps the separator at the start of the next piece (keep_separator=True)."""
    if separator:
        parts = re.split(f"({re.escape(separator)})", text)
        splits = [parts[i] + parts[i + 1] for i in range(1, len(parts) - 1, 2)]
        if len(parts) % 2 == 0:
            splits += parts[-1:]
        splits = [parts[0], *splits]
    else:
        splits = list(text)
    return [s for s in splits if s != ""]


def _join(docs: list[str], separator: str) -> str | None:
    t = separator.join(docs).strip()
    return t or None


def _merge(splits: list[str], separator: str, size: int, overlap: int) -> list[str]:
    sep_len = len(separator)
    docs, current, total = [], [], 0
    for d in splits:
        n = len(d)
        if total + n + (sep_len if current else 0) > size:
            if current:
                doc = _join(current, separator)
                if doc is not None:
                    docs.append(doc)
                while total > overlap or (total + n + (sep_len if current else 0) > size and total > 0):
                    total -= len(current[0]) + (sep_len if len(current) > 1 else 0)
                    current = current[1:]
        current.append(d)
        total += n + (sep_len if len(current) > 1 else 0)
    doc = _join(current, separator)
    if doc is not None:
        docs.append(doc)
    return docs


def _recursive_split(text: str, separators: list[str], size: int, overlap: int) -> list[str]:
    final: list[str] = []
    separator, rest = separators[-1], []
    for i, s in enumerate(separators):
        if s == "":
            separator = s
            break
        if re.search(re.escape(s), text):
            separator, rest = s, separators[i + 1:]
            break
    good: list[str] = []
    for s in _split_keep(text, separator):
        if len(s) < size:
            good.append(s)
        else:
            if good:
                final.extend(_merge(good, "", size, overlap))
                good = []
            if not rest:
                final.append(s)
            else:
                final.extend(_recursive_split(s, rest, size, overlap))
    if good:
        final.extend(_merge(good, "", size, overlap))
    return final


def _locate(text: str, pieces: list[str], overlap: int) -> list[Chunk]:
    """Character offsets of each piece, found the way LangChain's add_start_index does."""
    out, prev_start, prev_len = [], -1, 0
    for p in pieces:
        offset = prev_start + prev_len - overlap if prev_start >= 0 else 0
        s = text.find(p, max(0, offset))
        if s < 0:
            s = text.find(p)
        s = max(s, 0)
        out.append(Chunk(p, s, s + len(p)))
        prev_start, prev_len = s, len(p)
    return out


def recursive(text: str, size: int, overlap: int, separators: list[str] | None = None) -> list[Chunk]:
    if overlap >= size:
        raise ValueError("The overlap must be smaller than the chunk size.")
    pieces = _recursive_split(text, separators or DEFAULT_SEPARATORS, size, overlap)
    return _locate(text, pieces, overlap)


# ---------------------------------------------------------------------------
# Sentences
# ---------------------------------------------------------------------------
_SENT_END = re.compile(r"(?<=[.!?…])(?<!\s[A-Z]\.)(?<!^[A-Z]\.)(?<!Dr\.)(?<!Mr\.)(?<!Ms\.)(?<!St\.)(?<!Mrs\.)(?<!Jr\.)(?<!Sr\.)(?<!No\.)([”\"’']?)\s+(?=[„“\"‘'(\[A-Z0-9À-Ý—–-])|\n{2,}")


def sentence_spans(text: str) -> list[tuple[int, int]]:
    """Sentence boundaries for Indonesian and English prose, plus paragraph breaks."""
    spans, start = [], 0
    for m in _SENT_END.finditer(text):
        end = m.start() + len(m.group(1) or "")
        if text[start:end].strip():
            spans.append((start, end))
        start = m.end()
    if text[start:].strip():
        spans.append((start, len(text)))
    # trim surrounding whitespace
    out = []
    for s, e in spans:
        while s < e and text[s].isspace():
            s += 1
        while e > s and text[e - 1].isspace():
            e -= 1
        if e > s:
            out.append((s, e))
    return out


def sentences(text: str, size: int, overlap_sentences: int = 1) -> list[Chunk]:
    spans = sentence_spans(text)
    out, i = [], 0
    while i < len(spans):
        j = i
        while j + 1 < len(spans) and spans[j + 1][1] - spans[i][0] <= size:
            j += 1
        s, e = spans[i][0], spans[j][1]
        out.append(Chunk(text[s:e], s, e))
        if j + 1 >= len(spans):
            break
        i = max(i + 1, j + 1 - overlap_sentences)
    return out


# ---------------------------------------------------------------------------
# Semantic
# ---------------------------------------------------------------------------
@dataclass
class SemanticTrace:
    spans: list[tuple[int, int]]
    distances: np.ndarray     # cosine distance between sentence i and i+1 (with neighbours)
    threshold: float
    breaks: list[int]         # cut after these sentence indices


def semantic(text: str, embed: Callable[[list[str]], np.ndarray], percentile: float = 90,
             max_size: int | None = None, buffer: int = 1) -> tuple[list[Chunk], SemanticTrace]:
    spans = sentence_spans(text)
    if len(spans) < 3:
        return [Chunk(text, 0, len(text))], SemanticTrace(spans, np.zeros(0), 0.0, [])
    sents = [text[s:e] for s, e in spans]
    windows = [" ".join(sents[max(0, i - buffer): i + buffer + 1]) for i in range(len(sents))]
    E = embed(windows)
    E = E / np.maximum(np.linalg.norm(E, axis=1, keepdims=True), 1e-12)
    dist = 1.0 - np.sum(E[:-1] * E[1:], axis=1)
    thr = float(np.percentile(dist, percentile))
    breaks = [i for i, d in enumerate(dist) if d > thr]
    out, first = [], 0
    for b in [*breaks, len(spans) - 1]:
        group = spans[first:b + 1]
        if not group:
            continue
        # a semantic group longer than max_size is split again on sentences
        if max_size and group[-1][1] - group[0][0] > max_size:
            sub = text[group[0][0]:group[-1][1]]
            for c in sentences(sub, max_size, 0):
                out.append(Chunk(c.text, c.start + group[0][0], c.end + group[0][0]))
        else:
            out.append(Chunk(text[group[0][0]:group[-1][1]], group[0][0], group[-1][1]))
        first = b + 1
    return out, SemanticTrace(spans, dist, thr, breaks)


# ---------------------------------------------------------------------------
def split(text: str, strategy: str, size: int, overlap: int, embed=None, percentile: float = 90) -> list[Chunk]:
    if strategy == "fixed_chars":
        return fixed_chars(text, size, overlap)
    if strategy == "fixed_tokens":
        return fixed_tokens(text, size, overlap)
    if strategy == "recursive":
        return recursive(text, size, overlap)
    if strategy == "sentences":
        return sentences(text, size, overlap)
    if strategy == "semantic":
        return semantic(text, embed, percentile, max_size=size)[0]
    raise ValueError(strategy)


def stats(chunks: list[Chunk], source_len: int) -> dict:
    lens = np.array([len(c.text) for c in chunks]) if chunks else np.zeros(1)
    covered = sum(c.end - c.start for c in chunks)
    return {"chunks": len(chunks), "mean": float(lens.mean()), "min": int(lens.min()), "max": int(lens.max()),
            "duplication": max(0.0, covered / max(1, source_len) - 1)}
