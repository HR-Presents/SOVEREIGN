
import unittest

from sovereign.audio.streaming import SentenceBuffer


class SentenceBufferTests(unittest.TestCase):

    def test_partial_sentence(self):

        buffer = SentenceBuffer()

        self.assertEqual(
            buffer.feed("Sovereign is"), []
        )

        self.assertEqual(
            buffer.feed(" ready. "),
            ["Sovereign is ready."]
        )

    def test_multiple_sentences(self):

        buffer = SentenceBuffer()

        self.assertEqual(
            buffer.feed(
                "Sovereign is ready. All systems are local. "
            ),
            [
                "Sovereign is ready.",
                "All systems are local."
            ]
        )

    def test_flush(self):

        buffer = SentenceBuffer()
        buffer.feed("Atlas.")

        self.assertEqual(
            buffer.flush(), ["Atlas."]
        )

        self.assertEqual(buffer.flush(), [])

    def test_empty(self):

        buffer = SentenceBuffer()

        self.assertEqual(buffer.feed(""), [])
        self.assertEqual(buffer.flush(), [])

    def test_abbreviation(self):

        buffer = SentenceBuffer()

        self.assertEqual(
            buffer.feed("Please contact Dr. "),
            []
        )

        self.assertEqual(
            buffer.feed("Smith tomorrow. "),
            ["Please contact Dr. Smith tomorrow."]
        )

    def test_decimal(self):

        buffer = SentenceBuffer()

        self.assertEqual(
            buffer.feed("The value is 3.14. "),
            ["The value is 3.14."]
        )

    def test_long_text(self):

        buffer = SentenceBuffer()

        segments = buffer.feed("word " * 100)

        self.assertTrue(segments)

        self.assertTrue(all(
            len(segment) <= buffer.MAX_CHARS
            for segment in segments
        ))

    def test_preserves_text(self):

        buffer = SentenceBuffer()

        chunks = [
            "The local model ",
            "is ready. ",
            "All processing ",
            "is offline."
        ]

        segments = []

        for chunk in chunks:
            segments.extend(buffer.feed(chunk))

        segments.extend(buffer.flush())

        self.assertEqual(
            " ".join(segments),
            "".join(chunks)
        )


if __name__ == "__main__":
    unittest.main()
