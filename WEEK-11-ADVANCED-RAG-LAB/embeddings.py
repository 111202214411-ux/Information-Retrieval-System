"""
embeddings.py: the embedding models from the lecture, with an offline fallback.

  multilingual-e5-small                    multilingual (100 languages incl. Indonesian), 384 d, ~470 MB.
                                           Needs the prefixes "query: " and "passage: ".
  paraphrase-multilingual-MiniLM-L12-v2    50+ languages incl. Indonesian, 384 d, ~470 MB
  all-MiniLM-L6-v2                         the model in the lecture's code; English only, 384 d, ~90 MB
  LSA (offline)                            TF-IDF reduced with truncated SVD, fitted on the knowledge base.
                                           No download and no PyTorch; matches words, not meaning.

The collection mixes Indonesian and English, and most questions are in Indonesian, so a multilingual
model is the default. This module does not depend on Streamlit.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer

MODELS = {
    "multilingual-e5-small": {"repo": "intfloat/multilingual-e5-small", "query": "query: ", "passage": "passage: ",
                              "note": "multilingual, the lecture's multilingual-e5 in its small size"},
    "paraphrase-multilingual-MiniLM-L12-v2": {"repo": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
                                              "query": "", "passage": "", "note": "multilingual"},
    "all-MiniLM-L6-v2": {"repo": "sentence-transformers/all-MiniLM-L6-v2", "query": "", "passage": "",
                         "note": "the lecture's model; English only"},
}
LSA = "LSA (offline)"
CHOICES = [*MODELS, LSA]


def _norm(X: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(X, axis=1, keepdims=True)
    return (X / np.where(n == 0, 1, n)).astype(np.float32)


@dataclass
class Encoder:
    name: str
    real: bool                       # False for LSA
    model: object = None
    query_prefix: str = ""
    passage_prefix: str = ""
    _vec: TfidfVectorizer | None = field(default=None, repr=False)
    _svd: TruncatedSVD | None = field(default=None, repr=False)

    @property
    def fitted(self) -> bool:
        return self.real or self._svd is not None

    def fit(self, passages: list[str], dims: int = 256) -> "Encoder":
        """LSA only: learn the vocabulary and the latent space from the knowledge base."""
        if not self.real:
            self._vec = TfidfVectorizer(sublinear_tf=True, min_df=1, ngram_range=(1, 1),
                                        token_pattern=r"(?u)\b\w\w+\b")
            X = self._vec.fit_transform(passages)
            n = max(2, min(dims, X.shape[0] - 1, X.shape[1] - 1))
            self._svd = TruncatedSVD(n_components=n, random_state=0).fit(X)
        return self

    def _encode(self, texts: list[str], prefix: str) -> np.ndarray:
        if self.real:
            return np.asarray(self.model.encode([prefix + t for t in texts], normalize_embeddings=True,
                                                batch_size=32, show_progress_bar=False), dtype=np.float32)
        if self._svd is None:
            raise RuntimeError("LSA must be fitted on the passages first.")
        return _norm(self._svd.transform(self._vec.transform(texts)))

    def passages(self, texts: list[str]) -> np.ndarray:
        return self._encode(texts, self.passage_prefix)

    def queries(self, texts: list[str]) -> np.ndarray:
        return self._encode(texts, self.query_prefix)

    @property
    def dim(self) -> int:
        if self.real:
            get = getattr(self.model, "get_embedding_dimension", None) or self.model.get_sentence_embedding_dimension
            return int(get())
        return int(self._svd.n_components) if self._svd is not None else 0


def load(choice: str) -> tuple[Encoder, str | None]:
    """Return (encoder, reason the transformer could not be used, or None)."""
    if choice == LSA:
        return Encoder(LSA, False), None
    spec = MODELS[choice]
    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(spec["repo"], device="cpu")
    except ImportError:
        return Encoder(LSA, False), "sentence-transformers is not installed"
    except Exception as e:                                      # no internet, Hub unavailable, out of memory, …
        return Encoder(LSA, False), f"the model could not be loaded ({type(e).__name__}: {str(e)[:120]})"
    return Encoder(choice, True, model, spec["query"], spec["passage"]), None


def standalone(encoder: Encoder, texts: list[str]) -> np.ndarray:
    """Embeddings for texts that are not in the knowledge base (used by semantic chunking).
    LSA is fitted on the texts themselves."""
    if encoder.real:
        return encoder.passages(texts)
    return Encoder(LSA, False).fit(texts, dims=64).passages(texts)
