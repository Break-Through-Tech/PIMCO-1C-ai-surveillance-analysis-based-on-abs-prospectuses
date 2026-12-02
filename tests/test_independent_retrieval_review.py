import tempfile
import unittest
from pathlib import Path

import prospectus_evaluation as ev
import prospectus_review as review
from gradio_app import ROOT, build_app
from gradio_review import FILING, INDEPENDENT, ReviewWorkspace, independent_metrics
from prospectus_backend import ProspectusBackend


@unittest.skipUnless((ROOT / "data/processed/abs_openai_semantic.faiss").is_file(),
                     "Restore the processed artifact bundle")
class IndependentRetrievalReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = ProspectusBackend(ROOT)
        cls.workspace = ReviewWorkspace(cls.backend)
        cls.benchmark_run, _ = cls.workspace.current()

    def test_joins_all_primary_rows_read_only(self):
        workspace = self.workspace
        human = workspace.human_dir("passages") / "passages.csv"
        before = human.read_bytes() if human.is_file() else None
        kind, entries = workspace.queue(INDEPENDENT)
        self.assertEqual(kind, "passages")
        self.assertEqual(len(entries), 75)
        self.assertTrue(all(review.valid_passage(self.backend, r) for r, _ in entries))
        self.assertEqual(sum(s["ai_disagreement"] for _, s in entries), 11)
        result = independent_metrics(workspace, self.benchmark_run)
        self.assertEqual((result["precision_at_5"]["n"], result["filing_recall_at_5"]["n"]), (15, 6))
        self.assertAlmostEqual(result["precision_at_5"]["value"], .44)
        self.assertEqual(human.read_bytes() if human.is_file() else None, before)

    def test_all_filing_proposals_and_tamper_rejection(self):
        rows = self.workspace.filing_proposals(self.benchmark_run)
        self.assertEqual(len(rows), 7)
        self.assertTrue(all(len(r) == 12 for r in rows.values()))
        self.assertEqual(sum(r["classification"] == "Uncertain" for r in rows["q01"]), 11)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "filings.csv"
            source = [r.copy() for group in rows.values() for r in group]
            source[0]["supporting_excerpt"] = "invalid excerpt"
            ev.write_csv(path, source, source[0].keys())
            with self.assertRaisesRegex(ValueError, "invalid evidence"):
                review.load_ai_filing_reviews(path, self.backend, self.workspace.rows(self.benchmark_run, "filing_truth"))

    def test_gradio_review_shows_both_proposal_types(self):
        app = build_app(self.backend)
        open_item = next(f.fn for f in app.fns.values() if f.name == "open_item")
        for workflow, marker in ((INDEPENDENT, "Earlier AI"), (FILING, "AI proposal")):
            kind, items = self.workspace.queue(workflow)
            identity = ev.digest(review.key(kind, items[0][0]))
            result = open_item(workflow, "All", False, identity)
            self.assertIn(marker, result[1])
            self.assertIn("https://www.sec.gov/Archives/", result[2])
