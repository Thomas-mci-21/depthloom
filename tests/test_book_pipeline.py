from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from irvin_bot.book_pipeline import chunk_markdown_document, split_markdown_sections
from irvin_bot.utils import dump_markdown, read_jsonl


class BookPipelineTests(unittest.TestCase):
    def test_split_markdown_sections_promotes_chapter_markers(self) -> None:
        text = "Chapter 1\n\nAlpha\n\nChapter 2\n\nBeta"
        sections = split_markdown_sections(text, "Fallback")
        self.assertEqual(len(sections), 2)
        self.assertIn("chapter", sections[0].anchor)

    def test_chunk_markdown_document_writes_jsonl(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            markdown_path = root / "sample.md"
            markdown_path.write_text(
                dump_markdown(
                    {
                        "persona_id": "yalom",
                        "source_id": "gift_of_therapy",
                        "source_type": "book_private",
                        "title": "The Gift of Therapy",
                        "author_or_speaker": "Irvin D. Yalom",
                        "origin": "private://sample",
                        "rights_flag": "private_licensed_copy_required",
                        "citation_label": "YALOM-GIFT-THERAPY"
                    },
                    "## Chapter 1\n\nAlpha paragraph.\n\nBeta paragraph.\n\nGamma paragraph.",
                ),
                encoding="utf-8",
            )
            output_path = root / "sample.jsonl"
            records = chunk_markdown_document(markdown_path, output_path, max_chars=40, overlap_paragraphs=0)
            loaded = read_jsonl(output_path)
            self.assertGreaterEqual(len(records), 2)
            self.assertEqual(len(records), len(loaded))
            self.assertTrue(all(record["document_name"].startswith("YALOM-GIFT-THERAPY") for record in loaded))


if __name__ == "__main__":
    unittest.main()

