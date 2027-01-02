"""Turns text into embeddings: lists of numbers that capture its meaning.

The model runs on our own computer, so no text is sent to another company. It is
downloaded once (about 65 MB) the first time it is used.
"""

from functools import cache

from fastembed import TextEmbedding

from backend.database import PROJECT_ROOT

MODEL_NAME = "BAAI/bge-small-en-v1.5"


@cache  # load the model only once, and only when it is needed
def get_model() -> TextEmbedding:
    return TextEmbedding(MODEL_NAME, cache_dir=str(PROJECT_ROOT / ".model_cache"))


def embed_chunks(texts: list[str]) -> list[list[float]]:
    """Return one embedding for each piece of text that we store."""
    return [vector.tolist() for vector in get_model().passage_embed(texts)]


def embed_question(text: str) -> list[float]:
    """Return the embedding of a search question."""
    return next(iter(get_model().query_embed(text))).tolist()
