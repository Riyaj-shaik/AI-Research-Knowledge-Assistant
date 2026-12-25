"""
bm25.py - Exact-word ranking. Rare words count for more than common ones.
"""

import math
import re
from collections import Counter
from typing import List

STOP_WORDS = set(
    "a an and are as at be by can do does for from get have how i if in is it me my of on or "
    "should the to what when which who will with".split()
)


def tokenize(text: str) -> List[str]:
    """Lowercase words without stop words, with simple endings removed (claims → claim)."""
    words = re.findall(r"\w+", text.lower())
    return [re.sub(r"(ing|ed|es|s)$", "", w) if len(w) > 4 else w for w in words if w not in STOP_WORDS]


def bm25_scores(query: str, texts: List[str], k1: float = 1.5, b: float = 0.75) -> List[float]:
    """One score per text. 0 means that no query word appears in it."""
    documents = [Counter(tokenize(t)) for t in texts]
    lengths = [sum(d.values()) for d in documents]
    average = (sum(lengths) / len(lengths) if lengths else 0) or 1
    containing = Counter(word for d in documents for word in d)
    query_words = tokenize(query)

    scores = []
    for document, length in zip(documents, lengths):
        score = 0.0
        for word in query_words:
            count = document[word]
            if count:
                rarity = math.log(1 + (len(documents) - containing[word] + 0.5) / (containing[word] + 0.5))
                score += rarity * count * (k1 + 1) / (count + k1 * (1 - b + b * length / average))
        scores.append(score)
    return scores
