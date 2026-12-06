"""Utilitaires d'embeddings vectoriels (64 dimensions) et recherche semantique."""
import hashlib
import math
import re


EMBEDDING_DIM = 64


def compute_text_embedding(text: str, dim: int = EMBEDDING_DIM) -> list[float]:
    """Calcule un vecteur normalise L2 deterministe (feature hashing sur mots/n-grammes).
    Compatible pgvector(64) sur PostgreSQL et JSON sur SQLite sans appel reseau obligatoire."""
    vec = [0.0] * dim
    tokens = re.findall(r"[a-z0-9àâäéèêëîïôöùûüç]+", (text or "").lower())
    if not tokens:
        return vec

    for tok in tokens:
        h = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = int.from_bytes(h[:2], "big") % dim
        sign = 1.0 if (h[2] % 2 == 0) else -1.0
        vec[idx] += sign

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)
