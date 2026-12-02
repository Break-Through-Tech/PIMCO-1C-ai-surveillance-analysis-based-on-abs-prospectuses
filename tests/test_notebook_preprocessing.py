import json
import re
import unittest
from datetime import date
from pathlib import Path

import pandas as pd


class NotebookPreprocessingTests(unittest.TestCase):
    def test_word_counts_and_iso_dates(self):
        path = Path(__file__).resolve().parents[1] / "notebooks/btt_ai_fall_studio_pimco_1c.ipynb"
        notebook = json.loads(path.read_text(encoding="utf-8"))
        source = next("".join(cell["source"]) for cell in notebook["cells"]
                      if "# Count words without storing" in "".join(cell["source"]))
        texts = ["", "one  two\tthree", "words\u00a0with\u2003Unicode spaces", "word " * 200_000]
        dates = ["2026-04-08", "2025-01-06", "invalid", None]
        frame = pd.DataFrame({"clean_text": texts, "filing_date": dates})
        exec(compile(source, str(path), "exec"), {"pd": pd, "re": re, "df": frame})
        self.assertEqual(frame["word_count"].tolist(), [len(text.split()) for text in texts])
        self.assertEqual(frame["filing_date"].tolist(), [date(2026, 4, 8), date(2025, 1, 6), None, None])
        self.assertEqual(frame["filing_year"].dropna().tolist(), [2026, 2025])
