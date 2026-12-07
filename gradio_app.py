"""Local Gradio interface for ABS prospectus research."""
import argparse
import os
import re
from collections import Counter
from html import escape
from pathlib import Path

os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"

import gradio as gr
import pandas as pd

from gradio_review import evaluation_workspace
from prospectus_backend import MAX_NEW_QUERIES, ProspectusBackend, QueryError, sec_url

ROOT = Path(__file__).resolve().parent
ALL = ""
CSS = """
.gradio-container { width: min(88vw, 1800px) !important; max-width: none !important; margin-inline: auto !important; }
#research-grid {
  display: grid;
  grid-template-columns: minmax(0, 65fr) minmax(0, 35fr);
  align-items: start;
}
#research-grid > div { min-width: 0 !important; }
#brand { border-bottom: 1px solid var(--border-color-primary); padding: 4px 4px 12px; }
#brand h1 { font-size: 1.65rem; letter-spacing: -.035em; margin: 0 0 4px; }
#brand p, .quiet { color: var(--body-text-color-subdued); }
#evidence-scroll > div { max-height: 490px; overflow: auto; overflow-wrap: anywhere; padding-right: 8px; }
.review-evidence > div { max-height: 325px; overflow: auto; overflow-wrap: anywhere; }
.passage { border-top: 1px solid var(--border-color-primary); padding: 10px 2px; overflow-wrap: anywhere; }
.passage summary { cursor: pointer; font-weight: 600; }
.passage p { white-space: pre-wrap; margin: 8px 0; }
.passage a, .filing a { color: var(--link-text-color); text-decoration: underline; }
.passage small, .filing small { display: block; }
#research-grid .message { line-height: 1.65; }
#research-grid .message-row { padding-block: 5px; }
#research-grid .user .message { background: var(--background-fill-secondary); }
#research-grid .bot .message { background: var(--block-background-fill); }
#evidence-scroll .selected-turn { border-left: 3px solid #167d7c; padding: 8px 12px; background: var(--background-fill-secondary); }
#evidence-scroll .selected-turn small { display: block; color: var(--body-text-color-subdued); }
#evidence-scroll .passage { margin-block: 7px; padding: 9px 11px; border: 1px solid var(--border-color-primary); border-radius: 6px; }
#evidence-scroll .cited { border-left: 3px solid #167d7c; }
#evidence-scroll .additional { border-left: 3px solid var(--border-color-primary); }
#question-row, #example-row, #api-status-row {
  align-items: end;
  gap: 8px;
}
#api-status-row { align-items: center; }
#question-row button, #example-row button { flex: 0 0 auto; }
@media (max-width: 800px) {
  .gradio-container { width: 100% !important; }
  #research-grid { grid-template-columns: minmax(0, 1fr); }
}
"""


def theme():
    return gr.themes.Soft(primary_hue="teal", secondary_hue="slate", neutral_hue="slate",
                          font=["Inter", "system-ui", "sans-serif"]).set(
        body_background_fill="#f6f8fb", body_text_color="#18263a",
        block_background_fill="#ffffff", button_primary_background_fill="#103047",
        button_primary_background_fill_hover="#155368", button_primary_text_color="#ffffff",
        link_text_color="#14656a", link_text_color_dark="#6ce0d9",
    )


def filing_label(backend, file):
    if not file:
        return "All fully indexed filings"
    row = backend.files[file]
    return f"{row['deal_name'].strip()} · {row['filing_date']}"


def sec_link(url):
    valid = sec_url(url)
    return f'<a href="{escape(valid, quote=True)}" target="_blank" rel="noopener noreferrer">Open SEC filing ↗</a>' if valid else ""


def filing_details(backend, file):
    if not file or file not in backend.files:
        return ""
    row = backend.files[file]
    return (
        f'<div class="filing"><strong>{escape(filing_label(backend, file))}</strong>'
        f"<small>{escape(row['filing_type'])} · Accession {escape(row['accession'])} · "
        f"{escape(row['status'])} · {row['indexed_chunks']:,} / {row['total_chunks']:,} passages</small>"
        f"<small>{escape(file)}</small>{sec_link(row['doc_url'])}</div>"
    )


def passage_html(chunk, ref="", *, expanded=False, style=""):
    title = f"{ref} · " if ref else ""
    title += f"{chunk['deal_name'].strip()} · {chunk['filing_date']}"
    return (
        f"<details class='passage {style}'{' open' if expanded else ''}><summary>{escape(title)}</summary>"
        f"<small>{escape(chunk['file_name'])} · {escape(chunk['chunk_id'])}</small>"
        f"{sec_link(chunk['doc_url'])}<p>{escape(chunk['text'])}</p></details>"
    )


def evidence_html(backend, turn):
    if not turn:
        return '<p class="quiet">Choose an answer to inspect its SEC passages.</p>'
    result = turn["result"]
    header = (f'<div class="selected-turn"><small>Selected response · {escape(turn["origin"])}</small>'
              f"<strong>{escape(turn['question'])}</strong>"
              f"<small>{escape(filing_label(backend, turn['file']))}</small></div>")
    cited = set(re.findall(r"\[(S\d+)\]", result["answer"]))
    groups = {"Cited passages": [], "Additional retrieved passages": []}
    known = set()
    for source in result.get("sources") or []:
        ref = source.get("reference", "")
        chunk = backend.resolve_source(source)
        if (not chunk or chunk["file_name"] not in backend.complete_files
                or (turn["file"] and chunk["file_name"] != turn["file"])):
            continue
        known.add(ref)
        group = groups["Cited passages" if ref in cited else "Additional retrieved passages"]
        group.append(passage_html(chunk, f"[{ref}]", expanded=ref in cited and not group,
                                  style="cited" if ref in cited else "additional"))
    warnings = sorted(cited - known)
    if warnings:
        header += f"<p>Unresolved citations {escape(', '.join(warnings))}.</p>"
    if not known:
        header += "<p>No matching source passages are available.</p>"
    return header + "".join(f"<h4>{label}</h4>{''.join(items)}" for label, items in groups.items() if items)


def append_turn(backend, state, question, file=None, *, example=None, allow_api=False):
    question = (question or "").strip()
    if not question and not example:
        return state, "Enter a research question."
    turn = dict(question=question, file=file or None, result=None, origin=None, error=None)
    try:
        if example:
            turn.update(question=example["result"]["question"], file=example["file"],
                        result=example["result"], origin="Saved example")
        else:
            result, origin = backend.analyze(question, file or None, allow_api, state)
            sources = result.get("sources") or []
            if (not isinstance(result.get("answer"), str) or not isinstance(sources, list)
                    or any(not isinstance(source, dict) for source in sources)):
                raise ValueError("Invalid cached answer format")
            turn.update(result=result, origin=origin)
    except QueryError as error:
        turn["error"] = str(error) if str(error) else "Live credentials are unavailable. Saved examples are available."
    except Exception as error:
        turn["error"] = (
            "The provider rate or quota limit was reached. Saved examples are available."
            if getattr(error, "status_code", None) == 429 else
            "Analysis could not be completed. Try a saved example or check that the restored artifacts match."
        )
    state["turns"].append(turn)
    return state, turn["error"] or ""


def conversation_view(backend, state):
    messages, choices = [], []
    for index, turn in enumerate(state["turns"]):
        messages.append({"role": "user", "content": turn["question"]})
        answer = turn["error"]
        if turn["result"] is not None:
            result = turn["result"]
            urls = {}
            for source in result.get("sources") or []:
                chunk = backend.resolve_source(source)
                if chunk and chunk["file_name"] in backend.complete_files and (
                    not turn["file"] or chunk["file_name"] == turn["file"]
                ):
                    if source.get("reference") and (url := sec_url(chunk["doc_url"])):
                        urls[source["reference"]] = url

            def citation_link(match):
                ref = match[1]
                return f"[{ref}](<{urls[ref]}>)" if ref in urls else match[0]

            answer = re.sub(r"\[(S\d+)\]", citation_link, result["answer"])
            choices.append((f"{index + 1} · {turn['question']}", str(index)))
        provenance = (f"{turn['origin']} · {filing_label(backend, turn['file'])}"
                      if turn['result'] is not None else "Analysis unavailable")
        messages.append({"role": "assistant", "content": f"**{provenance}**\n\n{answer}"})
    selected = choices[-1][1] if choices else None
    turn = state["turns"][int(selected)] if selected is not None else None
    return messages, gr.update(choices=choices, value=selected), evidence_html(backend, turn)


def explorer_rows(backend, query="", issuer="", year="", form="", status=""):
    query = (query or "").strip().casefold()
    return sorted(
        (row for row in backend.files.values()
         if (not issuer or row["deal_name"].strip() == issuer)
         and (not year or str(row["filing_year"]) == year)
         and (not form or row["filing_type"] == form)
         and (not status or row["status"] == status)
         and query in " ".join(str(row[k]) for k in ("deal_name", "file_name", "accession")).casefold()),
        key=lambda row: (row["filing_date"], row["file_name"]), reverse=True,
    )


def explorer_table(rows):
    columns = ["Issuer or deal", "Filed", "Form", "Index status", "Indexed passages"]
    return pd.DataFrame(
        [[r["deal_name"].strip(), r["filing_date"], r["filing_type"], r["status"],
          r["indexed_chunks"]] for r in rows], columns=columns,
    )


def build_app(backend, *, live_enabled=False, heldout=None):
    coverage = Counter(r["status"] for r in backend.files.values())
    choices = sorted((filing_label(backend, file), file) for file in backend.complete_files)
    examples = {example["key"]: example for example in backend.examples()}
    filings = list(backend.files.values())
    with gr.Blocks(title="ABS Surveillance | Research Assistant", analytics_enabled=False,
                   fill_width=True) as app:
        gr.Markdown(
            f"# ABS Surveillance\nSEC prospectus research · Break Through Tech AI Studio × PIMCO  \n"
            f"**{len(filings)} processed** · **{coverage['Fully indexed']} fully indexed** · "
            f"{coverage['Partially indexed']} partially indexed · {coverage['Not indexed']} not indexed",
            elem_id="brand",
        )
        with gr.Tabs(selected="research") as tabs:
            with gr.Tab("Research Assistant", id="research"):
                gr.Markdown("Ask standalone questions. Include the filing or context each question needs.")
                session = gr.State({"turns": [], "new_attempts": 0})
                with gr.Row(elem_id="research-grid"):
                    with gr.Column(scale=65, min_width=360):
                        scope = gr.Dropdown([("All fully indexed filings", ALL), *choices], value=ALL,
                                            label="Document scope", interactive=True)
                        metadata = gr.HTML(visible=False)
                        gr.Markdown("#### Conversation")
                        chat = gr.Chatbot(label="Conversation", show_label=False, height=280, layout="bubble",
                                          buttons=["copy"], feedback_options=(), allow_tags=False,
                                          allow_file_downloads=False,
                                          placeholder="Select a saved example or ask a prospectus question.")
                        with gr.Row(elem_id="question-row"):
                            question = gr.Textbox(label="Research question", placeholder="Ask about an SEC prospectus",
                                                  lines=1, scale=8, min_width=170)
                            submit = gr.Button("Ask", variant="primary", elem_id="send", min_width=88)
                        with gr.Row(elem_id="api-status-row"):
                            live = gr.Checkbox(label="Authorize live API calls for this submission",
                                               visible=live_enabled, min_width=250)
                            attempts = gr.Markdown(f"{MAX_NEW_QUERIES} live attempts available this session."
                                                   if live_enabled else "Offline mode · Saved and cached answers")
                        with gr.Row(elem_id="example-row"):
                            example = gr.Dropdown([(e["label"], k) for k, e in examples.items()],
                                                  label="Saved examples", interactive=True, min_width=170)
                            load = gr.Button("Load example", size="sm")
                            reset = gr.Button("New conversation", size="sm")
                        status = gr.Markdown()
                    with gr.Column(scale=35, min_width=300):
                        gr.Markdown("### Supporting evidence")
                        selected = gr.Dropdown(label="Answer to inspect", interactive=True)
                        evidence = gr.HTML(evidence_html(backend, None), elem_id="evidence-scroll")

                def outputs(state, message):
                    remaining = MAX_NEW_QUERIES - state["new_attempts"]
                    return (state, *conversation_view(backend, state), "", False, message,
                            f"{remaining} live attempts available this session." if live_enabled else
                            "Offline mode · Saved and cached answers")

                def ask(state, query, file, approved):
                    return outputs(*append_turn(backend, state, query, file, allow_api=live_enabled and approved))

                def saved(state, key):
                    if key not in examples:
                        return outputs(state, "Choose an available saved example.")
                    return outputs(*append_turn(backend, state, "", example=examples[key]))

                def clear(state):
                    state["turns"] = []
                    return outputs(state, "")

                def select_evidence(state, value):
                    turns = state["turns"]
                    if value is not None and value.isdecimal() and int(value) < len(turns):
                        turn = turns[int(value)]
                        if turn["result"] is not None:
                            return evidence_html(backend, turn)
                    return evidence_html(backend, None)

                out = [session, chat, selected, evidence, question, live, status, attempts]
                queue = dict(concurrency_id="conversation", concurrency_limit=1, api_visibility="private")
                gr.on([question.submit, submit.click], ask, [session, question, scope, live], out, **queue)
                load.click(saved, [session, example], out, **queue)
                gr.on([reset.click, chat.clear], clear, [session], out, **queue)
                selected.input(select_evidence, [session, selected], evidence, **queue)
                scope.change(lambda file: (gr.update(value=filing_details(backend, file), visible=bool(file)), False),
                             scope, [metadata, live], api_visibility="private")
                tabs.select(lambda: False, outputs=live, api_visibility="private")
            with gr.Tab("Prospectus Explorer", id="explorer"):
                search = gr.Textbox(label="Search filings", placeholder="Issuer, filename, or accession")
                with gr.Row():
                    issuer = gr.Dropdown([("All issuers", ALL), *sorted({r["deal_name"].strip() for r in filings})],
                                         value=ALL, label="Issuer or deal")
                    year = gr.Dropdown([("All years", ALL), *sorted({str(r["filing_year"]) for r in filings}, reverse=True)],
                                       value=ALL, label="Year")
                    form = gr.Dropdown([("All forms", ALL), *sorted({r["filing_type"] for r in filings})],
                                       value=ALL, label="Filing form")
                    index_status = gr.Dropdown([("All statuses", ALL), *sorted(coverage)], value=ALL,
                                               label="Index status")
                ordered = explorer_rows(backend)
                count = gr.Markdown(f"{len(ordered)} matching filings")
                table = gr.Dataframe(explorer_table(ordered), interactive=False, max_height=360)
                inspect = gr.Dropdown([(filing_label(backend, r["file_name"]), r["file_name"]) for r in ordered],
                                      label="Inspect filing", interactive=True)
                details = gr.HTML()
                open_research = gr.Button("Research this filing", interactive=False, variant="primary")

                def filter_explorer(*filters):
                    rows = explorer_rows(backend, *filters)
                    options = [(filing_label(backend, row["file_name"]), row["file_name"]) for row in rows]
                    return (f"{len(rows)} matching filings", explorer_table(rows),
                            gr.update(choices=options, value=None), "", gr.update(interactive=False))

                def inspect_filing(file):
                    return filing_details(backend, file), gr.update(interactive=file in backend.complete_files)

                filters = [search, issuer, year, form, index_status]
                gr.on([x.input for x in filters], filter_explorer, filters,
                      [count, table, inspect, details, open_research], api_visibility="private")
                inspect.input(inspect_filing, inspect, [details, open_research], api_visibility="private")
                open_research.click(
                    lambda file: (gr.update(selected="research"), file, False)
                    if file in backend.complete_files else (gr.skip(), gr.skip(), False),
                    inspect, [tabs, scope, live], api_visibility="private",
                )
            evaluation_workspace(app, backend, filing_details, passage_html, heldout=heldout)
    return app.queue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=7860)
    parser.add_argument("--heldout-manifest", type=Path, help="Open the separate finalized held-out workspace.")
    parser.add_argument("--enable-live-api", action="store_true",
                        help="Enable per-submission consent only after project-owner approval.")
    args = parser.parse_args()
    try:
        backend = ProspectusBackend(ROOT)
    except (OSError, RuntimeError, ValueError, KeyError):
        raise SystemExit("Unable to load the matching processed artifacts. See the README for setup.") from None
    heldout = None
    if args.heldout_manifest:
        from prepare_evaluation import heldout_directory

        try:
            heldout, _ = heldout_directory(backend, args.heldout_manifest)
        except (ValueError, KeyError, OSError):
            raise SystemExit("The held-out manifest or checkpoint does not match.") from None
    build_app(backend, live_enabled=args.enable_live_api, heldout=heldout).launch(
        server_name="127.0.0.1", server_port=args.port, share=False, show_error=False,
        ssr_mode=False, enable_monitoring=False, footer_links=[],
        blocked_paths=[str(ROOT / ".env"), str(ROOT / ".git")],
        theme=theme(), css=CSS,
    )


if __name__ == "__main__":
    main()
