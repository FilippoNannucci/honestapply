"""search_cv: the TOOL. Finds the CV lines closest in MEANING to a requirement.

Embeddings (Lecture 4) + retrieval (Lecture 9): every CV line and the requirement become vectors
with bge-m3 (a multilingual BERT-family encoder, run locally by Ollama); the closest vectors win.
So "BI tool" finds "Power BI", and "conoscenza di SQL" finds "SQL (PostgreSQL)".
No vector database: a CV has ~30 lines, a NumPy array is enough (Chroma would only pay off with many CVs).
"""
import numpy as np
from openai import OpenAI

from . import config
from .cv import CVLine

_client = OpenAI(base_url=config.EMBED_BASE_URL, api_key="ollama")


def embed(texts: list[str]) -> np.ndarray:
    """One vector per text, scaled to length 1, so a dot product is the cosine similarity."""
    response = _client.embeddings.create(model=config.EMBED_MODEL, input=texts)
    vectors = np.array([item.embedding for item in response.data])
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


class CVIndex:
    """The CV lines and their vectors, computed once per run."""

    def __init__(self, lines: list[CVLine]):
        self.lines = lines
        self.vectors = embed([_with_context(line) for line in lines])

    def search_cv(self, query: str, k: int = 3) -> list[tuple[CVLine, float]]:
        """The k CV lines most similar to the query, with their similarity (0 = unrelated, 1 = same meaning)."""
        query_vector = embed([query])[0]
        similarities = self.vectors @ query_vector
        best = np.argsort(-similarities)[:k]
        return [(self.lines[i], float(similarities[i])) for i in best]


def _with_context(line: CVLine) -> str:
    # "Business Analyst Intern ...: Built weekly dashboards in Power BI" is clearer than the bullet alone
    return f"{line.context}: {line.text}" if line.context else line.text
