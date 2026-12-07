"""Gradio evaluation and human review using the existing versioned artifacts."""
import json
import re
from html import escape

import gradio as gr
import pandas as pd

import prospectus_evaluation as ev
import prospectus_review as review
import prospectus_task2 as task2

PRIMARY = "Primary passages"
ALL = "All passages"
AI = "AI suggestions"
INDEPENDENT = "Independent AI passage review"
FILING = "Filing relevance"
ANSWERS = "Answer quality"
HELDOUT = "Held-out proposals"
RATINGS = ("PASS", "PARTIAL", "FAIL")
RELEVANCE = [("2 · Directly relevant", "2"), ("1 · Partially relevant", "1"), ("0 · Irrelevant", "0")]
DATA_ERRORS = (ValueError, OSError, RuntimeError, KeyError, TypeError)


class ReviewWorkspace:
    def __init__(self, backend, heldout=None):
        self.backend = backend
        self.heldout = heldout is not None
        self.directory = heldout or backend.processed / "evaluation_runs" / "task2_v1" / backend.index_digest[:16]

    def current(self):
        return review.latest_run(self.directory, self.backend.index_digest)

    def rows(self, run, kind):
        if kind == "heldout":
            return review.proposal_rows(self.backend)[1]
        return ev.review_rows(run / f"{kind}.csv")

    def filing_proposals(self, run):
        if self.heldout:
            return {}
        return review.load_ai_filing_reviews(
            self.backend.root / "eval" / "independent_ai_filing_reviews.csv",
            self.backend, self.rows(run, "filing_truth"))

    def human_dir(self, kind):
        if kind == "heldout":
            version, _ = review.proposal_rows(self.backend)
            return self.directory.parents[1] / version / self.backend.index_digest[:16] / "human"
        return self.directory / "human"

    def queue(self, mode, confidence="All", flagged=False):
        run, _ = self.current()
        if not run:
            raise ValueError("Restore a complete benchmark export matching the active checkpoint.")
        if mode in (AI, INDEPENDENT) and self.heldout:
            return "passages", []
        if mode in (PRIMARY, ALL, AI, INDEPENDENT):
            cases = json.loads((run / "questions.json").read_text(encoding="utf-8"))
            passages = self.rows(run, "passages")
            if mode in (AI, INDEPENDENT):
                independent = mode == INDEPENDENT
                name = "independent_ai_passage_reviews.csv" if independent else "ai_passage_reviews.csv"
                pairs = review.load_ai_passage_reviews(
                    self.backend.root / "eval" / name, passages, cases,
                    allow_empty_irrelevant=independent)
                if independent:
                    earlier = {
                        review.key("passages", old): old["relevance_score"]
                        for old, prior in review.load_ai_passage_reviews(
                            self.backend.root / "eval" / "ai_passage_reviews.csv", passages, cases)
                    }
                    saved = review.inputs(self.human_dir("passages"), "passages")
                    annotated = []
                    for suggestion, row in pairs:
                        identity = review.key("passages", row)
                        existing = saved.get(identity, row).get("relevance_label", "")
                        prior = earlier.get(identity)
                        annotated.append((suggestion | {
                            "prior_ai": prior, "independent": True,
                            "human_disagreement": bool(existing and existing != suggestion["relevance_score"]),
                            "ai_disagreement": prior is not None and prior != suggestion["relevance_score"],
                        }, row))
                    pairs = annotated
                return "passages", [(r, s) for s, r in pairs
                                    if (confidence == "All" or s["confidence"] == confidence)
                                    and (not flagged or s["human_review_recommended"] == "yes"
                                         or s.get("human_disagreement") or s.get("ai_disagreement"))]
            if mode == PRIMARY:
                positive = {c["id"] for c in cases if not c["abstention"]}
                passages = [r for r in passages if r["primary"] == "True" and int(r["rank"]) <= 5
                            and r["question_id"] in positive]
            return "passages", [(r, None) for r in passages]
        kind = {FILING: "filing_truth", ANSWERS: "answers", HELDOUT: "heldout"}[mode]
        return kind, [(r, None) for r in self.rows(run, kind)
                      if kind != "answers" or r["status"] == "ready_for_review"]

    def open(self, kind, row, suggestion):
        saved = review.inputs(self.human_dir(kind), kind).get(review.key(kind, row))
        if saved and saved.get("source_digest") not in (None, "", review.fingerprint(kind, row)):
            raise ValueError("This judgment belongs to a different evidence version.")
        return dict(kind=kind, row=row, suggestion=suggestion, expected=saved)

    def save(self, opened, values, confirmed):
        kind, row, old = (opened[k] for k in ("kind", "row", "expected"))
        if (old is not None or has_labels(kind, row)) and not confirmed:
            raise ValueError("Confirm the revision of the existing judgment.")
        if kind == "passages" and not review.valid_passage(self.backend, row):
            raise ValueError("The passage could not be matched to the current index.")
        def current_rows():
            run, _ = self.current()
            return self.rows(run, kind) if run else []

        review.save(self.human_dir(kind), kind, row, values, old, current_rows, self.backend.complete_files)
        return self.open(kind, row, opened["suggestion"])

    def recalculate(self):
        run, summary = self.current()
        if not run:
            raise ValueError("No matching benchmark export is available.")
        with ev.advisory_lock(self.directory / "human", ".review.lock"):
            return review.export_review(run, summary, self.backend.complete_files)

    def export_heldout(self):
        _, summary = self.current()
        version, rows = review.proposal_rows(self.backend)
        directory = self.human_dir("heldout")
        if not summary or not (directory / "heldout.csv").is_file():
            raise ValueError("Saved human approvals are required before export.")
        with ev.advisory_lock(directory, ".review.lock"):
            return review.approved_heldout(directory.parent, version, rows,
                                           summary["index"], self.backend.lookup)


def has_labels(kind, row):
    return any(row.get(field) for field in review.FIELDS[kind] if field != "review_notes")


def passage_values(opened, action, score, notes):
    suggestion = opened["suggestion"]
    if suggestion:
        if action == "Accept AI suggestion":
            score = suggestion["relevance_score"]
        elif action != "Override AI suggestion":
            raise ValueError("Choose whether to accept or override the AI suggestion.")
        label = "Independent AI proposal" if suggestion.get("independent") else "AI decision"
        notes = f"{(notes or '').strip()}\n{label} · {action} (suggested {suggestion['relevance_score']}).".strip()
    return {"relevance_label": score or "", "review_notes": notes}


def independent_metrics(workspace, run):
    cases = json.loads((run / "questions.json").read_text(encoding="utf-8"))
    _, items = workspace.queue(INDEPENDENT)
    rows = [row | {"primary": True, "relevance_label": suggestion["relevance_score"]}
            for row, suggestion in items]
    truths = []
    for qid, filings in workspace.filing_proposals(run).items():
        relevant = [r["file_name"] for r in filings if r["classification"] == "Relevant"]
        if relevant and all(r["classification"] != "Uncertain" for r in filings):
            truths.append(dict(question_id=qid, complete_verified="yes",
                               verified_relevant_files="; ".join(relevant)))
    return task2.aggregate(task2.score(cases, rows, truths, workspace.backend.complete_files))


def dashboard(workspace):
    run, summary = workspace.current()
    if not run:
        return ("No matching benchmark export is available.", [], [], [], [], "", [])
    backend = workspace.backend
    passages = workspace.rows(run, "passages")
    cases = json.loads((run / "questions.json").read_text(encoding="utf-8"))
    answers = workspace.rows(run, "answers")
    ready = [r for r in answers if r["status"] == "ready_for_review"]
    rated = sum(all(row.get(f) for f in ev.LABELS) for row in ready)
    reviewed = [
        [name.replace("_", " ").replace("at 5", "@5").capitalize(), result["n"],
         "Pending" if result["value"] is None else f"{result['value']:.1%}"]
        for name, result in summary["reviewed_metrics"].items()
    ]
    method_rows = ev.review_rows(run / "retrieval_metrics.csv")
    by_method = []
    for method in sorted({row["method"] for row in method_rows}):
        selected = [row for row in method_rows if row["method"] == method]
        for metric in summary["reviewed_metrics"]:
            scores = [float(row[metric]) for row in selected if row.get(metric)]
            value = f"{sum(scores) / len(scores):.1%}" if scores else "Pending"
            by_method.append([method, metric.replace("_", " ").replace("at 5", "@5"), len(scores), value])
    dimensions = [[name.replace("_", " ").capitalize(), r["n"],
                   *([r["PASS"], r["PARTIAL"], r["FAIL"]] if r["n"] else ["Pending", "—", "—"])]
                  for name, r in summary["answer_scores"].items()]
    ranks = [[r["question_id"], r["method"], r["evidence_status"], r["matched_at_8"], r["candidate_count"]]
             for r in ev.review_rows(run / "rank_comparison.csv")]
    semantic = len({r["question_id"] for r in passages if r["method"] == "approved_semantic"})
    ai_rows = []
    try:
        _, items = workspace.queue(AI)
        scores = review.ai_precision([item for _, item in items])
        ai_rows = [[qid, f"{value:.0%}"] for qid, value in sorted(scores.items())]
        ai_note = (f"{len(items)} AI-judged passages · mean AI Precision@5 "
                   f"{sum(scores.values()) / len(scores):.1%}") if scores else "AI scores pending."
    except DATA_ERRORS:
        ai_note = "Saved AI suggestions are unavailable for this evidence version."
    coverage = (
        f"**{summary['offline_ranked']} / {summary['questions']}** {'held-out' if workspace.heldout else 'development'} questions ranked across "
        f"**{summary['complete_filings']}** fully indexed filings. Exact semantic rankings saved for "
        f"**{semantic} / {len(cases)}**.\n\n"
        f"**{len(ready)} / {len(answers)}** answers generated · **{rated}** fully human-rated. "
        + ("" if workspace.heldout else f"q19 abstention review: {summary['abstention_reviews'].get('q19') or 'pending'}.")
    )
    if not workspace.heldout:
        saved = review.inputs(workspace.human_dir("passages"), "passages")
        disputed = next((r for r in passages if r["question_id"] == "q01" and r["primary"] == "True"
                         and r["rank"] == "2" and r["file_name"].startswith("AMERICAN_EXPRESS_")), None)
        if disputed and saved.get(review.key("passages", disputed), disputed).get("relevance_label") == "2":
            coverage += ("\n\n**Human review flag · q01 rank 2.** The recorded score is 2. The excerpt discusses "
                         "paper investor certificates. Inspect the proposed correction in Independent AI passage review.")
    return coverage, reviewed, dimensions, ranks, ai_rows, ai_note, by_method


def evaluation_workspace(app, backend, filing_details, passage_html, *, heldout=None):
    workspace = ReviewWorkspace(backend, heldout)

    def safe_dashboard():
        try:
            result = dashboard(workspace)
            run, _ = workspace.current()
            sample = ""
            if run:
                first = next((row for row in workspace.rows(run, "passages")
                              if row["question_id"] == "q18" and row["rank"] == "1"
                              and row["method"] == "cached_hybrid_true_sale_replay"), None)
                if first and (chunk := review.valid_passage(backend, first)):
                    sample = passage_html(chunk, "q18 · First passage in revised replay")
            return (*result, sample)
        except DATA_ERRORS:
            return "The benchmark could not be read. Check that the local export is complete.", [], [], [], [], "", [], ""

    data = safe_dashboard()
    with gr.Tab("Evaluation", id="evaluation"):
        gr.Markdown("### Held-out benchmark" if heldout else "### Development benchmark")
        coverage = gr.Markdown(data[0])
        gr.Markdown("#### Human-reviewed retrieval · primary methods")
        metrics = gr.Dataframe(data[1], headers=["Metric", "Questions scored", "Value"], interactive=False)
        gr.Markdown("Passage scores require five human labels. Filing scores require a complete verified filing "
                    "set. Abstention cases are excluded from positive retrieval metrics.")
        with gr.Accordion("Human retrieval metrics by method", open=False):
            methods = gr.Dataframe(data[6], headers=["Method", "Metric", "Questions scored", "Value"],
                                   interactive=False)
        gr.Markdown("#### Human answer review")
        dimensions = gr.Dataframe(data[2], headers=["Dimension", "Scored", "Pass", "Partial", "Fail"],
                                  interactive=False)
        with gr.Accordion("Gold and candidate evidence overlap", open=False):
            ranks = gr.Dataframe(data[3], headers=["Question", "Method", "Evidence status", "Top 8 matches",
                                                    "Evidence candidates"], interactive=False)
            if not heldout:
                gr.Markdown("q17 and q18 have existing gold passages. Some true-sale replay results reduced overlap "
                            "with proposed AFS evidence. q19 tests whether background references are mistaken for collateral.")
            rank_sample = gr.HTML(data[7])
        gr.Markdown("#### AI passage judgments", visible=not heldout)
        ai_note = gr.Markdown(data[5], visible=not heldout)
        with gr.Accordion("AI Precision@5 by question", open=False, visible=not heldout):
            ai_scores = gr.Dataframe(data[4], headers=["Question", "AI Precision@5"], interactive=False)
        gr.Markdown("AI scores are suggestions. Explicit human acceptance or correction enters the human metrics. "
                    "Independent held-out testing is pending.", visible=not heldout)
        if not heldout:
            with gr.Accordion("Independent AI retrieval evaluation", open=False):
                try:
                    run, _ = workspace.current()
                    scored = independent_metrics(workspace, run) if run else {}
                except DATA_ERRORS:
                    scored = {}
                gr.Dataframe([[metric.replace("_", " "), result["n"],
                               "Pending" if result["value"] is None else f"{result['value']:.1%}"]
                              for metric, result in scored.items()],
                             headers=["Metric", "Questions scored", "AI value"], interactive=False)
                gr.Markdown("Filing metrics use proposed sets with a positive filing and no uncertain classifications.")
        refresh = gr.Button("Refresh saved metrics")
        dashboard_outputs = [coverage, metrics, dimensions, ranks, ai_scores, ai_note, methods, rank_sample]
        refresh.click(safe_dashboard, outputs=dashboard_outputs, api_visibility="private")

    with gr.Tab("Evaluation Review", id="review"):
        gr.Markdown("### Human review")
        with gr.Row():
            workflows = [PRIMARY, ALL, FILING, ANSWERS] if heldout else [PRIMARY, ALL, INDEPENDENT, AI, FILING, ANSWERS, HELDOUT]
            mode = gr.Dropdown(workflows, value=PRIMARY,
                               label="Workflow", interactive=True)
            confidence = gr.Dropdown(["All", "Low", "Medium", "High"], value="All",
                                     label="AI confidence", visible=False, interactive=True)
            flagged = gr.Checkbox(label="Only uncertain or disputed AI suggestions", visible=False)
        progress = gr.Markdown()
        item = gr.Dropdown(label="Review item", interactive=True)
        opened = gr.State(None)
        body = gr.Markdown()
        excerpts = gr.HTML(elem_classes="review-evidence")
        chunk_picker = gr.Dropdown(label="Inspect an indexed passage", visible=False, interactive=True)
        extra_chunk = gr.HTML()
        with gr.Group(visible=False) as form:
            action = gr.Radio(["Accept AI suggestion", "Override AI suggestion"], label="Human decision",
                              visible=False)
            score = gr.Radio(RELEVANCE, label="Passage relevance or override score", visible=False)
            with gr.Group(visible=False) as filing_fields:
                use_proposal = gr.Button("Copy AI-proposed relevant filings", size="sm", visible=not heldout)
                files = gr.Dropdown(sorted(backend.complete_files), multiselect=True,
                                    label="Verified relevant filings", interactive=True)
                inspected = gr.CheckboxGroup(sorted(backend.complete_files), label="Filings inspected")
                complete = gr.Checkbox(label="I verified the complete relevant filing set")
            with gr.Group(visible=False) as answer_fields:
                ratings = [gr.Dropdown([*RATINGS, "NA"] if field == "appropriate_abstention" else RATINGS,
                                       label=field.replace("_", " ").capitalize(), interactive=True)
                           for field in ev.LABELS]
            decision = gr.Radio(["approved", "needs_revision"], label="Held-out decision", visible=False)
            support = gr.Checkbox(label="I independently verified that the cited evidence supports this question", visible=False)
            notes = gr.Textbox(label="Reviewer notes", lines=3)
            confirmed = gr.Checkbox(label="Confirm revision of the existing judgment", visible=False)
            save = gr.Button("Save judgment", variant="primary")
        with gr.Row():
            reload_item = gr.Button("Reload review item", size="sm")
            next_item = gr.Button("Next review item", size="sm")
            recalculate = gr.Button("Recalculate and export metrics", size="sm")
            export_heldout = gr.Button("Export approved held-out set", size="sm", visible=not heldout)
        status = gr.Markdown()

        def choices(workflow, level, needs_review):
            ai = workflow in (AI, INDEPENDENT)
            try:
                kind, rows = workspace.queue(workflow, level, needs_review)
                saved = review.inputs(workspace.human_dir(kind), kind)
                def label(row, suggestion):
                    prefix = row["question_id"]
                    if kind == "passages":
                        prefix += f" · {row['method']} · rank {row['rank']}"
                    labeled = has_labels(kind, saved.get(review.key(kind, row), row))
                    flag = " · Disputed" if suggestion and suggestion.get("human_disagreement") else ""
                    return f"{prefix} · {'Reviewed' if labeled else 'Pending'}{flag} · {row['question']}"
                options = [(label(r, suggestion), ev.digest(review.key(kind, r))) for r, suggestion in rows]
                count = sum(has_labels(kind, saved.get(review.key(kind, r), r)) for r, _ in rows)
                message = f"**{count} / {len(rows)}** items with human judgments"
                if workflow == ANSWERS and not rows:
                    message = "No generated answers are ready for human review. See Evaluation for coverage."
                elif workflow == FILING:
                    count = sum(saved.get(review.key(kind, r), r).get("complete_verified") == "yes"
                                for r, _ in rows)
                    message = f"**{count} / {len(rows)}** complete filing sets verified."
                elif workflow == HELDOUT:
                    count = sum(saved.get(review.key(kind, r), {}).get("decision") == "approved" for r, _ in rows)
                    message = f"**{count} / {len(rows)}** proposals approved."
            except DATA_ERRORS:
                options, message = [], "The review queue could not be loaded for this evidence version."
            return gr.update(choices=options, value=options[0][1] if options else None), message, \
                gr.update(visible=ai), gr.update(visible=ai)

        review_outputs = [opened, body, excerpts, chunk_picker, extra_chunk, form, action, score,
                          filing_fields, files, inspected, complete, answer_fields, *ratings, decision, support, notes, confirmed, status]

        def open_item(workflow, level, needs_review, identity):
            try:
                if not identity:
                    raise LookupError()
                kind, rows = workspace.queue(workflow, level, needs_review)
                row, suggestion = next((r, s) for r, s in rows if ev.digest(review.key(kind, r)) == identity)
                snapshot = workspace.open(kind, row, suggestion)
                current = snapshot["expected"] or row
                heading = f"**{row['question_id']} · {escape(row['question'])}**"
                html = ""
                options = []
                if kind == "passages":
                    chunk = review.valid_passage(backend, row)
                    if not chunk:
                        raise ValueError("Passage provenance did not match.")
                    html = passage_html(chunk, f"[{row['source_ref']}]", expanded=True)
                    if suggestion:
                        heading += (f"\n\n**AI score {suggestion['relevance_score']} · {suggestion['confidence']} confidence**"
                                    f"\n\n{escape(suggestion['reasoning'])}")
                        if suggestion.get("independent"):
                            existing = current.get("relevance_label") or "Pending"
                            prior = suggestion.get("prior_ai", "Unavailable")
                            heading += f"\n\nExisting human rating **{existing}** · Earlier AI **{prior}**."
                            if suggestion["human_disagreement"]:
                                heading += " **Disagrees with the existing human rating.**"
                            if suggestion["ai_disagreement"]:
                                heading += " **Disagrees with the earlier AI.**"
                        if suggestion["supporting_excerpt"]:
                            html = f"<blockquote>{escape(suggestion['supporting_excerpt'])}</blockquote>" + html
                elif kind == "filing_truth":
                    heading += "\n\nVerify the full indexed scope before marking the relevant filing set complete."
                    run, _ = workspace.current()
                    candidates = [r for r in workspace.rows(run, "candidate_evidence")
                                  if r["question_id"] == row["question_id"]]
                    independent = workspace.filing_proposals(run).get(row["question_id"], [])
                    if independent:
                        snapshot["proposed_files"] = [r["file_name"] for r in independent
                                                      if r["classification"] == "Relevant"]
                        uncertain = sum(r["classification"] == "Uncertain" for r in independent)
                        heading += (f"\n\n**AI proposal** · {len(snapshot['proposed_files'])} relevant · "
                                    f"{uncertain} uncertain. Confirm each filing before saving.")
                        html = "".join(
                            filing_details(backend, r["file_name"])
                            + f"<p><strong>{escape(r['classification'])}</strong> · {escape(r['reasoning'])}</p>"
                            + f"<blockquote>{escape(r['supporting_excerpt'])}</blockquote>"
                            + passage_html(backend.lookup[r["chunk_id"]], "AI review source")
                            for r in independent)
                    else:
                        proposed = dict.fromkeys(r["file_name"] for r in candidates)
                        html = "<h4>Full indexed filing checklist</h4>" + "".join(
                            filing_details(backend, f) + (
                                "<small>Candidate evidence available</small>" if f in proposed else "")
                            for f in sorted(backend.complete_files))
                        for cid in dict.fromkeys(r["chunk_id"] for r in candidates):
                            if cid in backend.lookup:
                                html += passage_html(backend.lookup[cid], "Proposed evidence")
                    options = [(f"{c['deal_name'].strip()} · {c['filing_date']} · chunk {c['chunk_index']}", c["chunk_id"])
                               for c in backend.chunks if c["file_name"] in backend.complete_files]
                elif kind == "answers":
                    heading += "\n\n" + row["answer"]
                    checks = json.loads(row.get("citation_checks") or "{}")
                    if checks.get("unknown_citations"):
                        heading += "\n\nUnresolved citations " + ", ".join(checks["unknown_citations"])
                    if checks.get("all_sources_match") is False or checks.get("source_metadata_mismatches"):
                        heading += "\n\nSaved source mappings or filing metadata need review."
                    cited = set(re.findall(r"\[(S\d+)\]", row["answer"]))
                    if not cited:
                        heading += "\n\nThe answer contains no citation IDs."
                    if row["question_id"] == "q19":
                        heading += "\n\nCheck whether the answer distinguishes background mentions from collateral."
                    for source in json.loads(row["evidence_json"]):
                        chunk = backend.resolve_source(source)
                        ref = source["source_ref"]
                        if chunk and chunk["text"] == source["text"]:
                            designation = "Cited" if ref in cited else "Additional context"
                            html += passage_html(chunk, f"[{ref}] · {designation}")
                        else:
                            html += "<p>A source could not be matched to the current checkpoint.</p>"
                else:
                    heading += "\n\nTeam-authored proposal. Independent approval is needed before held-out scoring."
                    html = "".join(passage_html(backend.lookup[cid], "Proposed evidence") for cid in row["evidence"])
                return (
                    snapshot, heading, html, gr.update(choices=options, value=None, visible=bool(options)), "",
                    gr.update(visible=True), gr.update(value=None, visible=bool(suggestion)),
                    gr.update(value=current.get("relevance_label") or None, visible=kind == "passages"),
                    gr.update(visible=kind == "filing_truth"),
                    [f for f in current.get("verified_relevant_files", "").split("; ") if f in backend.complete_files],
                    sorted(backend.complete_files) if current.get("complete_verified") == "yes" else [],
                    current.get("complete_verified") == "yes", gr.update(visible=kind == "answers"),
                    *(current.get(field) or None for field in ev.LABELS),
                    gr.update(value=current.get("decision"), visible=kind == "heldout"),
                    gr.update(value=False, visible=kind == "heldout"),
                    current.get("review_notes", ""), gr.update(value=False, visible=bool(snapshot["expected"])
                                                               or has_labels(kind, row)), "",
                )
            except (LookupError, StopIteration):
                message = ""
            except DATA_ERRORS:
                message = "This item could not be opened. Check its evidence and reload the review queue."
            return (None, "", "", gr.update(choices=[], value=None, visible=False), "",
                    gr.update(visible=False), *[gr.skip()] * (len(review_outputs) - 7), message)

        def open_chunk(cid):
            chunk = backend.lookup.get(cid)
            return passage_html(chunk, expanded=True) if chunk and chunk["file_name"] in backend.complete_files else ""

        def save_item(snapshot, ai_action, relevance, chosen, inspected_files, verified, heldout, supported, note, confirm,
                      workflow, level, needs_review, *scores):
            if not snapshot:
                return gr.skip(), gr.skip(), gr.skip(), "Open a review item first."
            try:
                kind = snapshot["kind"]
                values = {"review_notes": note}
                if kind == "passages":
                    values = passage_values(snapshot, ai_action, relevance, note)
                elif kind == "filing_truth":
                    if verified and set(inspected_files or []) != backend.complete_files:
                        raise ValueError("Check all indexed filings before verifying a complete filing set.")
                    values.update(verified_relevant_files="; ".join(chosen or []), complete_verified="yes" if verified else "no")
                elif kind == "answers":
                    values.update({field: value or "" for field, value in zip(ev.LABELS, scores)})
                else:
                    if heldout == "approved" and not supported:
                        raise ValueError("Confirm that you independently verified the candidate evidence.")
                    values["decision"] = heldout or ""
                    if heldout == "approved":
                        values["review_notes"] = "\n".join(
                            part for part in ((note or "").strip(), "Independent evidence review affirmed.")
                            if part)
                updated = workspace.save(snapshot, values, confirm)
                progress_text = choices(workflow, level, needs_review)[1]
                return updated, progress_text, gr.update(value=False, visible=True), "Judgment saved."
            except DATA_ERRORS as error:
                message = str(error) if isinstance(error, ValueError) else "The judgment could not be saved."
                return gr.skip(), gr.skip(), gr.skip(), escape(message)

        def advance(workflow, level, needs_review, identity):
            options = choices(workflow, level, needs_review)[0]["choices"]
            ids = [value for _, value in options]
            if identity in ids and ids.index(identity) + 1 < len(ids):
                return ids[ids.index(identity) + 1]
            return gr.skip()

        def recalc():
            try:
                path, _ = workspace.recalculate()
                return (f"Exported {path.name} in the benchmark directory.", *safe_dashboard())
            except DATA_ERRORS:
                return ("Export failed. Check the current evidence version and review files.", *safe_dashboard())

        def heldout_export():
            try:
                path = workspace.export_heldout()
                return f"Exported {path.name} in the held-out benchmark directory."
            except DATA_ERRORS:
                return "An export requires matching human approval for every proposal."

        controls = [mode, confidence, flagged]
        event = dict(api_visibility="private", concurrency_id="review-workspace", concurrency_limit=1)
        gr.on([mode.input, confidence.input, flagged.input], choices, controls,
              [item, progress, confidence, flagged], **event).then(
                  open_item, [*controls, item], review_outputs, **event)
        app.load(choices, controls, [item, progress, confidence, flagged], **event).then(
            open_item, [*controls, item], review_outputs, **event)
        gr.on([item.input, reload_item.click], open_item, [*controls, item], review_outputs, **event)
        next_item.click(advance, [*controls, item], item, **event).then(
            open_item, [*controls, item], review_outputs, **event)
        chunk_picker.input(open_chunk, chunk_picker, extra_chunk, **event)
        use_proposal.click(
            lambda snapshot: snapshot.get("proposed_files", gr.skip()) if snapshot else gr.skip(),
            opened, files, **event)

        save.click(save_item, [opened, action, score, files, inspected, complete, decision, support, notes, confirmed,
                               *controls, *ratings], [opened, progress, confirmed, status], **event)
        recalculate.click(recalc, outputs=[status, *dashboard_outputs], **event)
        export_heldout.click(heldout_export, outputs=status, **event)
