import unittest

from sovereign.agent.evidence import (
    select_passages,
    informative_passage,
)


class EvidenceRankingQualityTests(unittest.TestCase):

    def test_filter_before_ranking(self):
        labels = [
            "Python",
            "Python Downloads",
            "Python Documentation",
            "Python Community",
            "Python News",
            "Python Events",
            "Python Software",
            "Python Jobs",
            "Python About",
            "Python Help",
        ]

        definition = (
            "Python is a high-level programming language "
            "used for software development."
        )

        text = "\n".join(labels + [definition])

        candidates = select_passages(
            "What is Python?",
            text,
            quality_only=True,
        )

        self.assertTrue(any(
            item["text"] == definition
            for item in candidates
        ))

    def test_only_informative_candidates(self):
        text = (
            "Python\nDownloads\n"
            "Python supports multiple programming paradigms."
        )

        candidates = select_passages(
            "What is Python?",
            text,
            quality_only=True,
        )

        self.assertTrue(candidates)

        self.assertTrue(all(
            informative_passage(item["text"])
            for item in candidates
        ))

    def test_exact_source_offsets(self):
        text = (
            "Python\n\n"
            "  Python is a general-purpose programming language."
            "\nDownloads"
        )

        candidates = select_passages(
            "What is Python?",
            text,
            quality_only=True,
        )

        self.assertTrue(candidates)

        for item in candidates:
            self.assertEqual(
                text[item["start"]:item["end"]],
                item["text"],
            )

    def test_labels_only_abstain(self):
        self.assertEqual(
            select_passages(
                "What is Python?",
                "Python\nDownloads\nDocumentation",
                quality_only=True,
            ),
            [],
        )

    def test_legacy_interface_preserved(self):
        candidates = select_passages(
            "What is Python?", "Python"
        )

        self.assertTrue(candidates)
        self.assertEqual(candidates[0]["text"], "Python")

    def test_candidate_limit_preserved(self):
        text = "\n".join(
            f"Python programming language example number {i}."
            for i in range(30)
        )

        candidates = select_passages(
            "What is Python?",
            text,
            quality_only=True,
        )

        self.assertEqual(len(candidates), 8)

        self.assertEqual(
            len({item["id"] for item in candidates}),
            len(candidates),
        )


if __name__ == "__main__":
    unittest.main()
