import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import prospectus_evaluation as ev
import prospectus_review as review
from gradio_review import PRIMARY, ReviewWorkspace, dashboard
from prepare_evaluation import ROOT, import_passage_reviews
from prospectus_backend import ProspectusBackend


class StreamingExportTests(unittest.TestCase):
    def test_digest_preserves_legacy_bytes(self):
        data = {"z": ["curly ’ and 中文", {"b": None, "a": Path("x")}],
                "a": [True, False, .48, 75, "line\r\nbreak" * 100_000]}
        original = json.dumps(data, sort_keys=True, default=str).encode("utf-8")
        self.assertEqual(ev.digest(data), hashlib.sha256(original).hexdigest())

    def test_csv_streaming_keeps_exact_bytes_and_immutability(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "review.csv"
            rows = [{"text": 'citation, “quoted”\r\nsecond line'}]
            ev.write_csv(path, iter(rows), ["text"])
            before = path.read_bytes()
            self.assertEqual(before, 'text\n"citation, “quoted”\r\nsecond line"\n'.encode())
            ev.write_csv(path, iter(rows), ["text"])
            with self.assertRaisesRegex(RuntimeError, "Existing export differs"):
                ev.write_csv(path, [{"text": "different"}], ["text"])
            self.assertEqual(path.read_bytes(), before)


class ConsolidatedExportTests(unittest.TestCase):
    def test_restore_from_bundle_reproduces_teammate_export(self):
        archive = ROOT / "eval/saivya_ratings_75.zip.zip"
        if not archive.is_file() or not (ROOT / "data/processed/abs_chunks.jsonl.gz").is_file():
            self.skipTest("Restore the processed data and teammate review archive.")
        backend = ProspectusBackend(ROOT)
        original = ReviewWorkspace(backend).directory / "run_26b79e8264c8dd7c"
        with tempfile.TemporaryDirectory() as temp, ZipFile(ROOT / "eval/pimco_evaluation_results.zip") as expected:
            run = Path(temp) / original.name
            shutil.copytree(original, run)
            self.assertEqual(import_passage_reviews(archive, backend, run), 83)
            self.assertEqual(import_passage_reviews(archive, backend, run), 0)
            summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
            exported, result = review.export_review(run, summary, backend.complete_files)
            self.assertEqual(exported.name, "run_4145a75b48b01a2d")
            for artifact in exported.iterdir():
                self.assertEqual(artifact.read_bytes(), expected.read(f"{exported.name}/{artifact.name}"))
            self.assertEqual(result["reviewed_metrics"]["precision_at_5"]["n"], 15)
            workspace = ReviewWorkspace(backend)
            workspace.directory = run.parent
            self.assertEqual(sum(bool(row["relevance_label"]) for row, _ in workspace.queue(PRIMARY)[1]), 75)
            self.assertIn("q01 rank 2", dashboard(workspace)[0])
            disputed = next(row for row, _ in workspace.queue(PRIMARY)[1]
                              if row["question_id"] == "q01" and row["rank"] == "2")
            human = run.parent / "human"
            saved = review.inputs(human, "passages")[review.key("passages", disputed)]
            self.assertEqual(saved["relevance_label"], "2")
            review.save(human, "passages", disputed, {"relevance_label": "0"}, saved,
                        lambda: ev.review_rows(exported / "passages.csv"), backend.complete_files)
            with self.assertRaisesRegex(ValueError, "Conflicting existing judgments"):
                import_passage_reviews(archive, backend, run)
            self.assertEqual(review.inputs(human, "passages")[review.key("passages", disputed)]["relevance_label"], "0")
