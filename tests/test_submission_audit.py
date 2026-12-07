import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pandas as pd

import prospectus_evaluation as ev
from prospectus_backend import generate_answer_from_passages


def hit(n, file="a.htm"):
    return dict(chunk_id=f"c{n}", file_name=file, deal_name="Deal",
                filing_date="2026-04-08", doc_url="https://www.sec.gov/Archives/test.htm",
                text=f"Source {n}")


class SubmissionAuditTests(unittest.TestCase):
    def test_scoped_answer_preserves_multiple_passages_and_rejects_foreign_sources(self):
        metrics = [{"question_id": "s01", "question": "A filing question"}]
        options = dict(case_files={"s01": "a.htm"})
        hits = [hit(1), hit(2)]
        plans = ev.answer_plan(metrics, {"s01": hits}, [], {}, "model", "v1", "prompt", **options)
        self.assertEqual([r["chunk_id"] for r in plans["s01"]["evidence"]], ["c1", "c2"])
        with self.assertRaisesRegex(ValueError, "outside the selected filing"):
            ev.answer_plan(metrics, {"s01": [hit(1, "b.htm")]}, [], {}, "model", "v1", "prompt", **options)
        self.assertEqual(ev.answer_plan([{"question_id": "q19", "question": "?"}], {}, [], {},
                                        "model", "v1", "prompt"), {})

    def test_unknown_live_citation_is_rejected_and_cache_ids_are_validated(self):
        evidence = ev.evidence_rows([hit(1)])
        message = SimpleNamespace(content="Unsupported citation [S9]")
        client = Mock()
        client.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=message, finish_reason="stop")], usage=None)
        with self.assertRaisesRegex(ValueError, "outside the supplied citation"):
            generate_answer_from_passages("Question", pd.DataFrame(evidence), require_api_client=lambda: client)
        result = {"answer": "Claim [S1] [S9]", "sources": [{"reference": "S9"}]}
        checks = ev.citation_checks(result, evidence)
        self.assertEqual(checks["unknown_citations"], ["S9"])
        self.assertEqual(checks["unmapped_citations"], ["S1"])
        self.assertFalse(checks["all_sources_match"])
        metrics = [{"question_id": "q05", "question": "Card collateral"}]
        plans = ev.answer_plan(metrics, {"q05": [hit(1)]}, [], {}, "model", "v1", "prompt")
        plan = plans["q05"]
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / f"q05_{plan['cache_id'][:20]}.json").write_text(
                json.dumps({"plan": plan, "result": result}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "identity or format mismatch"):
                ev.evaluate_answers(plans, metrics, temp, None)

    def test_na_is_only_valid_for_abstention(self):
        base = [{"case_id": "one", "factual_correctness": "", "appropriate_abstention": ""}]
        allowed = ev.merge_review_labels(base, [{"case_id": "one", "appropriate_abstention": "NA"}],
                                         ("case_id",), ev.LABELS)
        self.assertEqual(allowed[0]["appropriate_abstention"], "NA")
        with self.assertRaisesRegex(ValueError, "factual_correctness"):
            ev.merge_review_labels(base, [{"case_id": "one", "factual_correctness": "NA"}],
                                   ("case_id",), ev.LABELS)
