"""Deterministic relevance ranking for observed browser links."""

import re
import math
import unicodedata

from collections import Counter
from urllib.parse import unquote


class BrowserRelevanceRanker:

    MAX_RESULTS = 8

    STOP_WORDS = frozenset({
        "a", "an", "the", "to", "of", "in", "on",
        "for", "and", "or", "is", "are", "be",
        "i", "me", "my", "can", "could", "would",
        "please", "find", "show", "go", "get",
        "want", "need", "where", "how", "what",
        "page", "website", "main", "with", "it",
        "its", "this", "that", "completely",
    })

    @classmethod
    def tokens(cls, value):

        value = unicodedata.normalize(
            "NFKC", unquote(value)
        )

        value = re.sub(
            r"([a-z])([A-Z])", r"\1 \2", value
        )

        words = re.findall(
            r"[^\W_]+", value.casefold()
        )

        result = []

        for word in words:

            if word in cls.STOP_WORDS:
                continue

            if len(word) > 4 and word.endswith("ies"):
                word = word[:-3] + "y"

            elif len(word) > 3 and word.endswith("s"):
                if not word.endswith(("ss", "us", "is")):
                    word = word[:-1]

            result.append(word)

        return result

    @classmethod
    def rank(cls, objective, candidates):

        query = set(cls.tokens(objective))

        documents = {}

        for reference, item in candidates.items():

            label = set(cls.tokens(item["label"]))
            path = set(cls.tokens(item["path"]))

            documents[reference] = (label, path)

        frequencies = Counter()

        for label, path in documents.values():
            frequencies.update(label | path)

        count = len(documents)

        def weight(token):
            return 1.0 + math.log(
                (count + 1) /
                (frequencies[token] + 1)
            )

        scored = []

        for reference, item in candidates.items():

            label, path = documents[reference]

            label_matches = query & label
            path_matches = query & path

            score = (
                2.0 * sum(
                    weight(t) for t in label_matches
                )
                + 3.0 * sum(
                    weight(t) for t in path_matches
                )
            )

            if query:
                coverage = len(
                    query & (label | path)
                ) / len(query)

                score += 2.0 * coverage

            depth = len([
                part for part in item["path"].split("/")
                if part
            ])

            scored.append((
                -score,
                depth,
                reference,
            ))

        scored.sort()

        return {
            reference: dict(candidates[reference])
            for _, _, reference
            in scored[:cls.MAX_RESULTS]
        }
