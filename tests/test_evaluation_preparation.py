import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import prospectus_evaluation as ev
import prospectus_review as review
from gradio_app import ROOT, build_app
from gradio_review import FILING, HELDOUT, ReviewWorkspace, PRIMARY
from prepare_evaluation import development, rank_heldout
from prospectus_backend import ProspectusBackend


@unittest.skipUnless((ROOT / "data/processed/abs_openai_semantic.faiss").is_file(),
                     "Restore the processed artifact bundle")
class PreparationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = ProspectusBackend(ROOT)

    def test_development_batches_are_scoped_and_capped(self):
        with patch.object(self.backend, "require_client", side_effect=AssertionError("Provider call")):
            plan = development(self.backend)
        self.assertEqual(plan["index"]["faiss_sha256"], self.backend.index_digest)
        self.assertEqual(len(plan["scopes"]), 16)
        self.assertIn("TOYOTA", plan["scopes"]["q17"])
        self.assertIsNone(plan["scopes"]["q19"])
        for key in ("embedding_batches", "completion_batches"):
            self.assertTrue(all(0 < len(batch) <= 3 for batch in plan[key]))
        covered = set(plan["answer_cache_hits"]) | {qid for batch in plan["completion_batches"] for qid in batch}
        self.assertEqual(covered, set(plan["scopes"]))

    def test_heldout_workflow_isolated_and_requires_approved_evidence(self):
        backend = self.backend
        _, summary = ReviewWorkspace(backend).current()
        version, rows = review.proposal_rows(backend)
        with tempfile.TemporaryDirectory() as tmp, patch.object(backend, "processed", Path(tmp)), \
                patch.object(backend, "require_client", side_effect=AssertionError("Provider call")):
            parent = Path(tmp) / "evaluation_runs" / version / backend.index_digest[:16]
            with self.assertRaisesRegex(ValueError, "approval"):
                review.approved_heldout(parent, version, rows, summary["index"], backend.lookup)
            unsupported = rows[0] | {"evidence": []}
            with self.assertRaisesRegex(ValueError, "supporting candidate"):
                review.save(parent / "human", "heldout", unsupported, {"decision": "approved"},
                            None, lambda: [unsupported], backend.complete_files)
            for row in rows:
                review.save(parent / "human", "heldout", row, {"decision": "approved"},
                            None, lambda: rows, backend.complete_files)
            manifest = review.approved_heldout(parent, version, rows, summary["index"], backend.lookup)
            with self.assertRaises(PermissionError):
                rank_heldout(backend, manifest, question_ids=("h01",))
            run, result = rank_heldout(backend, manifest)
            self.assertEqual(result["offline_ranked"], len(rows))
            self.assertEqual(result["answer_cases_ready"], 0)
            self.assertEqual(result["answer_cases_prepared"], len(rows))
            self.assertEqual(result["reviewed_metrics"]["precision_at_5"], {"n": 0, "value": None})
            self.assertIn(manifest.stem, run.parts)
            workspace = ReviewWorkspace(backend, run.parent)
            kind, queue = workspace.queue(PRIMARY)
            self.assertTrue(queue and all(row["question_id"].startswith("h") for row, _ in queue))
            for row, _ in queue[:5]:
                workspace.save(workspace.open(kind, row, None), {"relevance_label": "2"}, False)
            _, scored = workspace.recalculate()
            self.assertEqual(scored["reviewed_metrics"]["precision_at_5"], {"n": 1, "value": 1.0})
            self.assertTrue(build_app(backend, heldout=run.parent).config["dependencies"])
            from prospectus_backend import LLM_MODEL, PROMPT_VERSION

            def mocked_answer(question, evidence, scope):
                return dict(question=question, model=LLM_MODEL, prompt_version=PROMPT_VERSION,
                            answer="Temporary test answer [S1]", sources=[])

            with patch.object(backend, "generate", side_effect=mocked_answer) as generate:
                updated, result = rank_heldout(backend, manifest, approved=True, question_ids=("h01",))
            generate.assert_called_once()
            self.assertEqual(result["answer_cases_ready"], 1)
            self.assertEqual(updated.parent, run.parent)

    def test_recovery_preserves_a_newer_judgment_and_original_revision(self):
        backend = self.backend
        run, _ = ReviewWorkspace(backend).current()
        passages = ev.review_rows(run / "passages.csv")
        row = passages[0]
        with tempfile.TemporaryDirectory() as tmp:
            source, dest = Path(tmp) / "old", Path(tmp) / "new"
            review.save(source, "passages", row, {"relevance_label": "1"},
                        None, lambda: passages, backend.complete_files)
            review.save(dest, "passages", row, {"relevance_label": "2"},
                        None, lambda: passages, backend.complete_files)
            self.assertEqual(review.restore_passage_reviews(source, dest, passages, backend), 0)
            self.assertEqual(review.inputs(dest, "passages")[review.key("passages", row)]["relevance_label"], "2")
            self.assertEqual(len(list((dest / "revisions").glob("*.json"))), 2)
            changed = [r | {"text": "different"} if r is row else r for r in passages]
            with self.assertRaisesRegex(ValueError, "does not match"):
                review.restore_passage_reviews(source, dest, changed, backend)

    def test_review_handlers_require_full_filing_check_and_independent_confirmation(self):
        workspace = ReviewWorkspace(self.backend)
        app = build_app(self.backend)
        save_item = next(fn.fn for fn in app.fns.values() if fn.name == "save_item")
        kind, filings = workspace.queue(FILING)
        filing = workspace.open(kind, *filings[0])
        indexed = sorted(self.backend.complete_files)
        _, _, _, status = save_item(filing, None, None, indexed[:1], indexed[:-1], True,
                                    None, False, "", False, FILING, "All", False)
        self.assertIn("Check all indexed filings", status)
        kind, proposals = workspace.queue(HELDOUT)
        proposal = workspace.open(kind, *proposals[0])
        _, _, _, status = save_item(proposal, None, None, [], [], False, "approved", False,
                                    "", False, HELDOUT, "All", False)
        self.assertIn("independently verified", status)
