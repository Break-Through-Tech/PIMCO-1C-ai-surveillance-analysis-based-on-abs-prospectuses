import json
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import prospectus_evaluation as ev
import prospectus_review as review
from gradio_app import (
    ROOT, append_turn, build_app, conversation_view, evidence_html, explorer_rows,
)
from gradio_review import AI, ANSWERS, FILING, HELDOUT, PRIMARY, ReviewWorkspace, dashboard, passage_values
from prospectus_backend import ProspectusBackend, question_cache_path


@unittest.skipUnless((ROOT / "data/processed/abs_openai_semantic.faiss").is_file(),
                     "Restore the processed data bundle to run Gradio integration tests")
class GradioIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = ProspectusBackend(ROOT)
        cls.examples = {e["key"]: e for e in cls.backend.examples()}

    def test_build_private_gradio_app_and_offline_submit(self):
        app = build_app(self.backend)
        functions = list(app.fns.values())
        self.assertTrue(all(f.api_visibility == "private" for f in functions))
        ask = next(f.fn for f in functions if f.name == "ask")
        with patch.object(self.backend, "require_client", side_effect=AssertionError("Unexpected API request")) as client:
            state, _, _, _, _, consent, message, _ = ask(
                {"turns": [], "new_attempts": 0}, "Uncached browser test", "", True)
        client.assert_not_called()
        self.assertIn("no saved answer", message)
        self.assertEqual(state["new_attempts"], 0)
        self.assertFalse(consent)
        with patch.object(self.backend, "analyze", return_value=({"sources": "malformed"}, "Cached answer")):
            state, _, _, _, _, _, message, _ = ask(state, "Malformed cache test", "", False)
        self.assertIn("Analysis could not be completed", message)
        self.assertIsNone(state["turns"][-1]["result"])
        clear = next(f.fn for f in functions if f.name == "clear")
        self.assertEqual(clear({"turns": state["turns"], "new_attempts": 2})[0],
                         {"turns": [], "new_attempts": 2})

    def test_saved_demos_grounding_and_old_evidence(self):
        state = {"turns": [], "new_attempts": 0}
        with patch.object(self.backend, "require_client", side_effect=AssertionError("Unexpected API request")) as client:
            for key in ("collections", "paper", "cross", "insufficient"):
                demo = self.examples[key]
                state, message = append_turn(self.backend, state, "", example=demo)
                self.assertFalse(message)
                self.assertFalse(demo["result"]["unknown_citations"])
                sources = [self.backend.resolve_source(s) for s in demo["result"]["sources"]]
                self.assertTrue(all(sources))
                if demo["file"]:
                    self.assertEqual({s["file_name"] for s in sources}, {demo["file"]})
                else:
                    self.assertEqual(len({s["file_name"] for s in sources}), 8)
                    self.assertIn("January 6, 2025 filing", demo["result"]["answer"])
                    self.assertNotIn("January 5, 2025 filing", demo["result"]["answer"])
        client.assert_not_called()
        messages, _, newest = conversation_view(self.backend, state)
        self.assertEqual(len(messages), 8)
        self.assertIn("not established by the supplied evidence", messages[-1]["content"])
        self.assertIn("[S1](<https://www.sec.gov/Archives/", messages[1]["content"])
        self.assertIn("[S1]", newest)
        self.assertIn("Cited passages", newest)
        self.assertIn("Additional retrieved passages", newest)
        old = evidence_html(self.backend, state["turns"][0])
        self.assertIn("Collections", old)
        self.assertIn("related Payment Date", old)
        self.assertIn("https://www.sec.gov/Archives/", old)

    def test_explorer_covers_all_filings_and_nonindexed_filters(self):
        self.assertEqual(len(explorer_rows(self.backend)), 122)
        self.assertEqual(len(explorer_rows(self.backend, status="Fully indexed")), 12)
        self.assertEqual(len(explorer_rows(self.backend, status="Partially indexed")), 1)
        self.assertEqual(len(explorer_rows(self.backend, status="Not indexed")), 109)
        self.assertTrue(explorer_rows(self.backend, "toyota", year="2026", form="424H"))
        self.assertEqual(explorer_rows(self.backend, "no-such-issuer"), [])

    def test_matching_cache_is_reused_without_retrieval(self):
        demo = self.examples["cross"]
        question = "An exact cached custom question"
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            cache = question_cache_path(
                question, None, 8, cache_dir=directory, order_hash=self.backend.order_hash,
                source_hash=self.backend.source_hash, indexed_count=self.backend.index.ntotal)
            cache.write_text(json.dumps(demo["result"] | {"question": question}))
            state = {"turns": [], "new_attempts": 3}
            with patch.object(self.backend, "cache_dir", directory), patch.object(self.backend, "search") as search:
                state, message = append_turn(self.backend, state, question)
            self.assertFalse(message)
            self.assertEqual(state["turns"][-1]["origin"], "Cached answer")
            self.assertEqual(state["new_attempts"], 3)
            search.assert_not_called()

    def test_actual_index_retrieval_stays_in_scope_with_mock_embedding(self):
        demo = self.examples["collections"]
        chunk_id = demo["result"]["sources"][0]["chunk_id"]
        vector = self.backend.vectors[next(i for i, c in enumerate(self.backend.chunks) if c["chunk_id"] == chunk_id)]
        client = Mock()
        client.embeddings.create.return_value = SimpleNamespace(data=[SimpleNamespace(embedding=vector.tolist())])
        with patch.object(self.backend, "require_client", return_value=client):
            scoped = self.backend.search(demo["result"]["question"], file_name=demo["file"])
            cross = self.backend.search(demo["result"]["question"], unique_filings=True)
        self.assertIn(chunk_id, scoped["chunk_id"].values)
        self.assertEqual(set(scoped["file_name"]), {demo["file"]})
        self.assertEqual(len(set(cross["file_name"])), len(cross))
        self.assertTrue(set(cross["file_name"]) <= self.backend.complete_files)
        self.assertTrue(all(self.backend.resolve_source(row) for row in cross.to_dict("records")))

    def test_existing_review_artifacts_and_dashboard(self):
        workspace = ReviewWorkspace(self.backend)
        self.assertEqual(len(workspace.queue(PRIMARY)[1]), 75)
        self.assertEqual(len(workspace.queue(AI)[1]), 75)
        self.assertTrue(workspace.queue(FILING)[1])
        self.assertTrue(workspace.queue(HELDOUT)[1])
        self.assertFalse(workspace.queue(ANSWERS)[1])
        self.assertIn("16 / 16", dashboard(workspace)[0])
        self.assertIn("75 AI-judged passages", dashboard(workspace)[5])

    def test_review_at_fourteen_and_explicit_override_with_audit(self):
        workspace = ReviewWorkspace(self.backend)
        run = workspace.directory / "run_26b79e8264c8dd7c"
        if not run.is_dir():
            self.skipTest("Restore the original unlabeled Task 2 export for the fixture.")
        with tempfile.TemporaryDirectory() as folder:
            # Exercise actual evidence keys and text using disposable judgments only.
            workspace.directory = Path(folder) / "task2_v1" / self.backend.index_digest[:16]
            shutil.copytree(run, workspace.directory / run.name)
            kind, primary = workspace.queue(PRIMARY)
            for row, _ in primary[:14]:
                workspace.save(workspace.open(kind, row, None),
                               {"relevance_label": "0", "review_notes": "Temporary test"}, False)
            human = workspace.human_dir(kind)
            self.assertEqual(len(review.inputs(human, kind)), 14)
            for row, _ in primary:
                self.assertTrue(review.valid_passage(self.backend, row))
            _, suggestions = workspace.queue(AI)
            first, suggestion = suggestions[0]
            opened = workspace.open(kind, first, suggestion)
            values = passage_values(opened, "Override AI suggestion", "2", "Temporary override")
            with self.assertRaisesRegex(ValueError, "Confirm"):
                workspace.save(opened, values, False)
            updated = workspace.save(opened, values, True)
            self.assertEqual(updated["expected"]["relevance_label"], "2")
            with self.assertRaisesRegex(ValueError, "Another submission"):
                workspace.save(opened, values, True)
            another, suggestion = suggestions[14]
            accept = workspace.open(kind, another, suggestion)
            updated = workspace.save(accept, passage_values(accept, "Accept AI suggestion", None, ""), False)
            self.assertEqual(updated["expected"]["relevance_label"], suggestion["relevance_score"])
            exported, summary = workspace.recalculate()
            self.assertGreater(summary["reviewed_metrics"]["precision_at_5"]["n"], 0)
            self.assertTrue((exported / "retrieval_metrics.csv").is_file())
            self.assertEqual(len(list((human / "revisions").glob("*.json"))), 16)
            self.assertEqual(len(ev.review_rows(human / "passages.csv")), 15)


if __name__ == "__main__":
    unittest.main()
