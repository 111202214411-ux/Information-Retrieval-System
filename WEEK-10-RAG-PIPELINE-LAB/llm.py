"""
llm.py: the "Generate" step.

Two generators:

  LLM          any OpenAI-compatible chat completions API. Groq and Gemini both have a free tier;
               set the key in .streamlit/secrets.toml (see README) or paste it in the sidebar.
  Extractive   no API key needed: picks the sentences of the retrieved context that are most similar to
               the question and returns them with their source numbers. It cannot write new text or
               combine facts, so it shows retrieval quality, not generation.

This module does not depend on Streamlit.
"""

from __future__ import annotations

import json
import math
import re
import time
from dataclasses import dataclass, field

import numpy as np
import requests

import textutil as T

PROVIDERS = {
    "Groq": {"base_url": "https://api.groq.com/openai/v1", "model": "openai/gpt-oss-20b",
             "key_url": "https://console.groq.com/keys"},
    "Gemini": {"base_url": "https://generativelanguage.googleapis.com/v1beta/openai", "model": "gemini-3.8-flash",
               "key_url": "https://aistudio.google.com/apikey"},
    "OpenAI-compatible": {"base_url": "", "model": "", "key_url": ""},
}

PROMPT_TEMPLATE = """Anda adalah pustakawan untuk koleksi buku Bookshelf.
Jawab pertanyaan HANYA berdasarkan konteks di bawah. Jika jawabannya tidak ada di konteks, katakan bahwa
Anda tidak menemukannya di koleksi. Tulis nomor sumber yang Anda pakai, misalnya [1].
Jawab dalam bahasa yang sama dengan pertanyaan, singkat dan jelas.

Konteks:
{context}

Pertanyaan: {question}
Jawaban:"""

NO_RAG_TEMPLATE = """Jawab pertanyaan berikut dalam bahasa yang sama dengan pertanyaan, singkat dan jelas.

Pertanyaan: {question}
Jawaban:"""


@dataclass
class LLMConfig:
    provider: str = "Groq"
    api_key: str = ""
    model: str = ""
    base_url: str = ""

    @property
    def ready(self) -> bool:
        return bool(self.api_key and (self.base_url or PROVIDERS.get(self.provider, {}).get("base_url")))

    @property
    def url(self) -> str:
        base = self.base_url or PROVIDERS[self.provider]["base_url"]
        return base.rstrip("/") + "/chat/completions"

    @property
    def model_id(self) -> str:
        return self.model or PROVIDERS.get(self.provider, {}).get("model", "")


@dataclass
class Reply:
    text: str
    seconds: float
    tokens: list[tuple[str, float]] = field(default_factory=list)   # (token, logprob) when the API returns them
    usage: dict = field(default_factory=dict)
    note: str = ""


class LLMError(RuntimeError):
    pass


def chat(cfg: LLMConfig, messages: list[dict], temperature: float = 0.0, max_tokens: int = 600,
         logprobs: bool = False, json_mode: bool = False, timeout: int = 60) -> Reply:
    body = {"model": cfg.model_id, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    optional = {}
    if logprobs:
        optional["logprobs"] = True
    if json_mode:
        optional["response_format"] = {"type": "json_object"}
    if re.search(r"gpt-oss|gemini-[3-9]|gemini-2\.5", cfg.model_id):
        optional["reasoning_effort"] = "low"      # reasoning models: keep thinking short so the answer fits
    headers = {"Authorization": f"Bearer {cfg.api_key}", "Content-Type": "application/json"}
    t = time.perf_counter()
    note = ""
    for attempt in range(4):
        r = requests.post(cfg.url, headers=headers, data=json.dumps({**body, **optional}), timeout=timeout)
        if r.status_code == 400 and optional:            # a parameter the provider does not support: drop it
            dropped = optional.popitem()[0]
            note = f"the provider rejected `{dropped}`, so it was left out"
            continue
        if r.status_code == 429 and attempt < 3:          # free-tier rate limit: wait and retry
            time.sleep(float(r.headers.get("retry-after", 2 + 2 * attempt)))
            continue
        break
    if r.status_code != 200:
        try:
            msg = r.json().get("error", {}).get("message", r.text)
        except ValueError:
            msg = r.text
        raise LLMError(f"{cfg.provider} API error {r.status_code}: {str(msg)[:300]}")
    data = r.json()
    choice = data["choices"][0]
    text = (choice.get("message") or {}).get("content") or ""
    toks = []
    lp = choice.get("logprobs") or {}
    for item in (lp.get("content") or []):
        if item and "logprob" in item:
            toks.append((item.get("token", ""), float(item["logprob"])))
    return Reply(text.strip(), time.perf_counter() - t, toks, data.get("usage") or {}, note)


def complete(cfg: LLMConfig, prompt: str, temperature: float = 0.0, max_tokens: int = 600, **kw) -> Reply:
    return chat(cfg, [{"role": "user", "content": prompt}], temperature, max_tokens, **kw)


def parse_json(text: str) -> dict | list | None:
    m = re.search(r"\{.*\}|\[.*\]", text, flags=re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Prompt
# ---------------------------------------------------------------------------
def format_context(hits: list[dict], max_chars: int | None = None) -> str:
    parts = []
    for i, h in enumerate(hits, 1):
        text = h["text"] if not max_chars else h["text"][:max_chars]
        parts.append(f"[{i}] ({h['title']} · {h['kind_label']})\n{text}")
    return "\n\n".join(parts)


def build_prompt(question: str, hits: list[dict], template: str = PROMPT_TEMPLATE) -> str:
    return template.format(context=format_context(hits), question=question)


# ---------------------------------------------------------------------------
# Extractive generator (no API key)
# ---------------------------------------------------------------------------
_SPLIT = re.compile(r"(?<=[.!?…])(?<!\s[A-Z]\.)(?<!^[A-Z]\.)(?<!Dr\.)(?<!Mr\.)(?<!Ms\.)(?<!St\.)(?<!Mrs\.)(?<!Jr\.)(?<!Sr\.)(?<!No\.)[”\"’']?\s+|\n+")


_FIELD = re.compile(r"^(Pengarang|Jenis|Subgenre|Tahun terbit|Penerbit|Seri|Kata kunci|Suasana):")


def _sentences(text: str, title: str = "") -> list[str]:
    out = []
    for line in text.split("\n"):
        if re.match(r"^(Judul:|Ringkasan alur )", line):
            continue                                  # the title alone answers nothing
        if _FIELD.match(line):                        # catalog card fields are facts on their own
            out.append((f"{title} — " if title else "") + line.strip())
            continue
        for s in _SPLIT.split(line):
            s = s.strip()
            if len(s) > 2:
                out.append(s.removeprefix("Sinopsis: "))
    return out


def extractive_answer(question: str, hits: list[dict], embed_query, embed_texts, n_sentences: int = 2,
                      temperature: float = 0.0) -> dict:
    """Score every sentence of the retrieved context against the question and keep the best ones.

    score(sentence) = cosine(question, sentence) + 0.5 · (share of the question's content words found in the
                      sentence or in the title of its book)
    With temperature > 0 the sentences are sampled from softmax(score / temperature) instead of taken
    from the top, which shows what temperature does to generation."""
    cands = []
    for i, h in enumerate(hits, 1):
        for s in _sentences(h["text"], h.get("title", "")):
            cands.append((i, s, h.get("title", "")))
    if not cands:
        return {"text": "Tidak ada konteks.", "sentences": [], "table": []}
    q = embed_query([question])[0]
    S = embed_texts([s for _, s, _ in cands])
    cos = S @ q
    lex = np.array([T.coverage(question, s + " " + t) for _, s, t in cands])
    score = cos + 0.5 * lex
    if temperature > 0:
        p = np.exp((score - score.max()) / temperature)
        p /= p.sum()
        rng = np.random.default_rng()
        pick = list(rng.choice(len(cands), size=min(n_sentences, len(cands)), replace=False, p=p))
    else:
        p = None
        pick = list(np.argsort(-score)[:n_sentences])
    chosen = [(cands[i][0], cands[i][1]) for i in pick]
    text = " ".join(f"{s} [{src}]" for src, s in chosen)
    table = [{"source": f"[{src}]", "sentence": s, "cosine": float(cos[i]), "word overlap": float(lex[i]),
              "score": float(score[i]), **({"p": float(p[i])} if p is not None else {})}
             for i, (src, s, _) in enumerate(cands)]
    table.sort(key=lambda r: -r["score"])
    return {"text": text, "sentences": chosen, "table": table}


def softmax(x: np.ndarray, temperature: float = 1.0) -> np.ndarray:
    x = np.asarray(x, dtype=float) / max(temperature, 1e-9)
    e = np.exp(x - x.max())
    return e / e.sum()


def token_probs(tokens: list[tuple[str, float]]) -> list[tuple[str, float]]:
    return [(t, math.exp(lp)) for t, lp in tokens]
