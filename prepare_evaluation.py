"""Prepare offline evaluation batches or rank a finalized held-out manifest."""
import argparse
import json
import re
import shutil
import tempfile
from zipfile import ZipFile
from pathlib import Path

import pandas as pd

import prospectus_evaluation as ev
import prospectus_review as review
import prospectus_task2 as task2
from prospectus_backend import EMBEDDING_MODEL, LLM_MODEL, PROMPT_VERSION, SYSTEM_PROMPT, ProspectusBackend

ROOT = Path(__file__).resolve().parent


def development(backend):
    base = backend.processed / "evaluation_runs"
    directory = base / "task2_v1" / backend.index_digest[:16]
    run, summary = review.latest_run(directory, backend.index_digest)
    if not run:
        raise ValueError("Restore the matching development benchmark.")
    index = summary["index"]
    cases = json.loads((run / "questions.json").read_text(encoding="utf-8"))
    answers = ev.review_rows(run / "answers.csv")
    plans = {}
    for row in answers:
        qid = row["question_id"]
        scope = ("Only the supplied excerpts from fully indexed filings. Coverage is limited." if qid == "q19"
                 else "Evidence from the current fully indexed filing scope. Coverage is limited.")
        settings = dict(question=row["question"], index=index, model=LLM_MODEL,
                        prompt_version=PROMPT_VERSION, prompt_hash=ev.digest(SYSTEM_PROMPT),
                        retrieval_version=ev.RETRIEVAL_VERSION, scope=scope,
                        evidence=json.loads(row["evidence_json"]))
        if ev.digest(settings) != row["case_id"]:
            raise ValueError(f"Answer plan differs from the frozen benchmark: {qid}")
        plans[qid] = settings | {"cache_id": row["case_id"]}
    semantic = task2.semantic_snapshots(cases, index, directory / "semantic",
                                        backend.lookup, backend.complete_files)
    cache = ev.evaluate_answers(plans, answers, base / "answers", None)
    ready = {r["question_id"] for r in cache if r["status"] == "ready_for_review"}
    ready |= {r["question_id"] for r in answers if r["status"] == "ready_for_review"}
    priority = ["q17", "q18", "q19"]
    case_ids = [c["id"] for c in cases]
    ordered = priority + [qid for qid in case_ids if qid not in priority]

    def batches(existing):
        pending = [qid for qid in ordered if qid not in existing]
        return [pending[i:i + 3] for i in range(0, len(pending), 3)]

    return dict(index=index, scopes={c["id"]: c["file"] for c in cases},
                exact_semantic=sorted(semantic), answer_cache_hits=sorted(ready),
                embedding_batches=batches(semantic), completion_batches=batches(ready))


def heldout_directory(backend, manifest):
    """Verify the content-addressed manifest and identify its isolated workspace."""
    manifest = Path(manifest).resolve()
    parent = backend.processed / "evaluation_runs" / "heldout_proposals_v1" / backend.index_digest[:16]
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    index = payload["index"]
    if (manifest.parent != parent.resolve() or manifest.name != f"approved_{ev.digest(payload)[:16]}.json"
            or payload["version"] != "heldout_proposals_v1"
            or index["faiss_sha256"] != backend.index_digest or index["chunk_archive_sha256"] != backend.source_hash
            or index["chunk_order_sha256"] != backend.order_hash or index["vectors"] != backend.index.ntotal
            or index["embedding_model"] != EMBEDDING_MODEL):
        raise ValueError("The held-out manifest or checkpoint identity does not match.")
    return parent / manifest.stem / "offline_tfidf_v1", payload


def rank_heldout(backend, manifest, *, approved=False, question_ids=()):
    if question_ids and approved is not True:
        raise PermissionError("Held-out answer generation requires explicit API approval.")
    directory, payload = heldout_directory(backend, manifest)
    version, proposals = review.proposal_rows(backend)
    approved = review.approved_heldout(Path(manifest).resolve().parent, version, proposals,
                                      payload["index"], backend.lookup, write=False)
    if approved != Path(manifest).resolve():
        raise ValueError("The manifest does not match the independently approved proposals.")
    cases = []
    for row in payload["cases"]:
        evidence = {}
        for cid in row["approved_candidate_chunks"]:
            chunk = backend.lookup[cid]
            evidence.setdefault(chunk["file_name"], []).append(chunk["chunk_index"])
        cases.append(dict(id=row["id"], question=row["question"], file=row["file"], evidence=evidence,
                          issuers=[], abstention=False))
    # The development true-sale supplement is intentionally excluded for this frozen baseline.
    passages, candidates, comparisons, selected = task2.replay(
        cases, backend.chunks, backend.complete_files, backend.vectorizer, backend.matrix,
        lambda _: None, {}, {}, lexical_only=True)
    metrics = [dict(question_id=c["id"], question=c["question"]) for c in cases]
    index = payload["index"]
    plans = ev.answer_plan(metrics, selected, [], index, LLM_MODEL, PROMPT_VERSION, SYSTEM_PROMPT,
                           case_files={c["id"]: c["file"] for c in cases})
    with ev.advisory_lock(Path(manifest).resolve().parent, ".heldout_run.lock"):
        frozen = {p.parent for p in directory.parent.parent.glob("approved_*/offline_tfidf_v1/run_*/summary.json")}
        if any(p.parent != directory for p in frozen):
            raise ValueError("Scoring began for another finalized manifest under this checkpoint.")
        answer_rows = ev.evaluate_answers(
            plans, metrics, directory / "answer_cache",
            lambda plan: backend.generate(plan["question"], pd.DataFrame(plan["evidence"]), plan["scope"]),
            question_ids=question_ids, max_calls=len(set(question_ids)))
        with ev.advisory_lock(directory / "human", ".review.lock"):
            return task2.export(directory, index, version, cases, passages, candidates,
                                comparisons, answer_rows, backend.complete_files)


def import_passage_reviews(source, backend, run):
    """Import an archived human directory or the documented teammate ZIP layout."""
    passages = ev.review_rows(run / "passages.csv")
    destination = run.parent / "human"
    if source.is_dir():
        return review.restore_passage_reviews(
            source, destination, passages, backend, reject_conflicts=True)

    with tempfile.TemporaryDirectory() as temp, ZipFile(source) as archive:
        staging = Path(temp)
        names = [name for name in archive.namelist() if name == "human/passages.csv"
                 or re.fullmatch(r"human/revisions/passages_[0-9a-f]{64}\.json", name)]
        if "human/passages.csv" not in names or len(set(names)) != len(names):
            raise ValueError("The archive must contain one human/passages.csv and unique revision files.")
        for name in names:
            target = staging / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(name) as stream, target.open("xb") as output:
                shutil.copyfileobj(stream, output)
        return review.restore_passage_reviews(
            staging / "human", destination, passages, backend, reject_conflicts=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--heldout-manifest", type=Path)
    mode.add_argument("--restore-passage-reviews", type=Path, help="Archived human directory or ZIP with original revisions.")
    parser.add_argument("--answer-ids", nargs="+", default=(), help="Up to three approved held-out completions.")
    parser.add_argument("--authorize-live-api", action="store_true")
    args = parser.parse_args()
    if args.answer_ids and (not args.heldout_manifest or not args.authorize_live_api):
        parser.error("Held-out answer IDs require a manifest and explicit API authorization.")
    backend = ProspectusBackend(ROOT)
    if args.heldout_manifest:
        run, _ = rank_heldout(backend, args.heldout_manifest, approved=args.authorize_live_api,
                              question_ids=args.answer_ids)
        print(run.relative_to(ROOT))
    elif args.restore_passage_reviews:
        directory = backend.processed / "evaluation_runs" / "task2_v1" / backend.index_digest[:16]
        run, summary = review.latest_run(directory, backend.index_digest)
        if not run:
            parser.error("Restore the matching development benchmark first.")
        human = directory / "human"
        count = import_passage_reviews(args.restore_passage_reviews, backend, run)
        with ev.advisory_lock(human, ".review.lock"):
            exported, _ = review.export_review(run, summary, backend.complete_files)
        print(f"Restored {count} previously absent judgments. Exported {exported.relative_to(ROOT)}.")
    else:
        print(json.dumps(development(backend), indent=2))


if __name__ == "__main__":
    main()
