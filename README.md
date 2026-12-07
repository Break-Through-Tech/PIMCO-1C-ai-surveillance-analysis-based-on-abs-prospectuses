# PIMCO 1C - AI Surveillance Analysis Based on ABS Prospectuses
An AI assistant that answers plain-English questions about SEC asset-backed securities (ABS) prospectuses, finds the relevant deals, and cites the exact passages that support each answer.
---

### 👥 **Team Members**

| Name             | GitHub Handle | Contribution                                                             |
|------------------|---------------|--------------------------------------------------------------------------|
| Saivya Telang    | @saivyatelang | Data collection, text extraction, metadata organization, 20-question test set, evaluation review  |
| Mahi Sheth       | @Mahisheth      | Chunking, embeddings, LLM answers with citations, Streamlit app, evaluation pipeline  |
| Maxi Tran        | @ktranvu      | Semantic retrieval, hybrid search, search method comparison  |

---

## 🎯 **Project Highlights**

- Collected 122 SEC ABS prospectus records (form 424H, 2024–2026) from 15 issuers, including Toyota, Ford, Honda, CarMax, American Express, Verizon and Wells Fargo.
- Extracted and cleaned the text with Python, pandas and BeautifulSoup, and built an index with deal name, filing date, filing type and SEC links (metadata matched for 122 of 122 filings).
- Split the filings into 42,283 chunks and built hybrid search: OpenAI text-embedding-3-small vectors in a FAISS index, combined with TF-IDF keyword scores using Reciprocal Rank Fusion.
- Generated short answers with [S#] citations using an LLM with strict rules: use only the retrieved passages, cite every claim, and say when the evidence is missing.
- Built a Gradio app with a Research Assistant, Prospectus Explorer, Evaluation dashboard and human Evaluation Review workspace.
- Wrote a 20-question development bank with expected issuers and built a versioned evaluation benchmark with a human-review workflow.


---

## Run the Gradio application

Use Python 3.12 in a virtual environment. Run the commands from the cloned repository folder containing `gradio_app.py`.

1. Ask the team for its matching `pimco-processed-data.zip` through the team’s data-sharing channel. The supplied archive contains `data/processed/` at its root. In a fresh clone, extract it from the repository root with `python -m zipfile -e pimco-processed-data.zip .`. In an existing workspace, extract into a staging folder and merge the files you need. Back up any local `human/` directories, revision logs, and custom caches before replacing artifacts.
2. Confirm that `data/processed/` contains `abs_chunks.jsonl.gz`, `abs_openai_semantic.faiss`, and `abs_openai_semantic_state.json` from the same checkpoint. `task2_answers/` and `toyota_true_sale_rag_answer.json` provide saved answers. `evaluation_runs/task2_v1/` provides version-matched evaluation and review inputs. Keep the full bundle, including `abs_index.csv` and the Milestone 2 snapshots, for notebook replay.
3. Install dependencies and start the local app.

```bash
python -m pip install -r requirements.txt
python gradio_app.py
```

Open `http://127.0.0.1:7860`. Use `--port 7861` if the default port is busy. Gradio is the primary entry point. The legacy Streamlit app remains available at `streamlit run app.py --server.address 127.0.0.1`.

### Research Assistant and offline demo

Use **Saved examples** → **Load example**. Each answer shows its original scope. Use **Answer to inspect** to revisit the original passages for any answer after changing scope. Expand the citation cards for full text and use the SEC filing link to inspect the source.

| Saved example | What to show |
|---|---|
| Toyota · Collections timing | Open S1 for the conditions on holding collections until the related Payment Date and the two-business-day fallback. |
| Toyota · Paper and electronic custody | Open S1 and S4 for the distinction between possession and electronic control. |
| Cross-filing · Electronic custody | Compare Toyota S1 with AFS S3 or S4. American Express S2 is cited as an evidence limitation. |
| Toyota · Custodian identity | Show the answer's abstention and open S1/S4 to see what the filing establishes about custody. |

The transcript keeps multiple independent turns. Include the issuer, transaction and relevant facts in each question. **New conversation** clears the transcript and evidence selection while keeping the session attempt count. **Prospectus Explorer** indexes the metadata for 122 processed records. It identifies 12 fully indexed, one partially indexed, and 109 unindexed records. Research searches the 12 complete filings. The checkpoint contains 2,808 vectors, including 169 from the partial filing, out of 42,283 processed chunks.

### Live API authorization

Offline mode serves saved examples and matching cached answers. For explicitly approved live use, configure `API_KEY` or `OPENAI_API_KEY` in the ignored `.env` file and set `OPENAI_BASE_URL` for the approved endpoint if applicable. Start with `python gradio_app.py --enable-live-api` and check **Authorize live API calls for this submission** before a deliberate submission. The app permits three uncached attempts per browser session, with up to one query embedding and one completion each and retries disabled. Cached results reuse the existing index and do not consume attempts. The server binds to loopback and uses no sharing link.

### Tests and handoff

Run `python -m unittest discover -s tests -v` from the repository root. The Gradio integration tests use the matching local bundle and write disposable review fixtures in a temporary directory. Use the notebook for extraction, retrieval comparison and benchmark replay. Keep the existing live flags off for offline replay. Install the app dependencies and `ipykernel` in the selected Python environment before opening the notebook.

The [readiness report](docs/READINESS.md) records the repository audit, milestone checklist, demo screenshots, and remaining owners and approvals. The main open items are the q14 and s06 adjudications, the unresolved q01 filing set, answer-quality review, independent held-out validation, and advisor decisions on the corpus and ticker requirements.

## 🏗️ **Project Overview**

- This project is part of the Break Through Tech AI Program, developed with PIMCO as the AI Studio host company.
- ABS prospectuses average about 147,000 words each (83,000 to 586,000). Answering one question across many deals by hand takes hours.
- Goal: let a user ask a question in plain English, such as "Which deals appear to use paper (physical) custody?", and get back the relevant deals, a short answer, and the supporting passages with links to the SEC filing.
- Why it matters: analysts can screen many deals at once for features like custody, servicing and borrower credit quality, and every answer can be checked against its source.

---

## 📊 **Data Exploration**

- The current dataset contains:
  - **124 total files**
  - **122 HTM/HTML prospectus filings**
  - **SEC 424H filings**
  - Filing dates ranging from **2024–2026**
- The prospectus files were collected from **SEC EDGAR**.
- The HTM files were processed using **BeautifulSoup** to extract readable text.
- Each filing is represented as a row in a Pandas DataFrame.
- The filings cover 15 issuers across auto loans and leases, motorcycle loans, credit cards, phone device payment plans, and commercial mortgages. There are no empty documents or missing dates, names, CIKs, or SEC URLs.
- The current index includes:
  - Deal/entity name
  - Filing date
  - Filing type
  - File name
  - Extracted text
  - CIK
  - Accession number
  - Primary document name
  - SEC document URL
- SEC metadata was matched by filename to **122 of 122 local filings**. Five filenames map to multiple manifest accessions. The notebook resolves the current five from local HTML and SEC filing evidence and reports unresolved collisions without selecting a candidate.
- Initial keyword search baseline showed:
  - `"physical"` → **122 filings**
  - `"custodian"` → **122 filings**
  - `"paper"` → **122 filings**
  - `"custody"` → **94 filings**
  - `"physical custody"` → **0 filings**

Broad terms match nearly every filing, and the exact phrase matches none, because issuers describe the same idea in different words. Many top keyword hits were table-of-contents lines rather than substantive text. This motivated semantic search.


---

## 🧠 **Model Development**

| Step             | What we did | Why                                                             |
|------------------|---------------|--------------------------------------------------------------------------|
| Chunking   | 500-word chunks with 75-word overlap → 42,283 chunks. Each chunk keeps its deal name, filing date and SEC link. | Small enough to embed and cite; overlap keeps sentences that cross a boundary.  |
| Embeddings       | 	OpenAI text-embedding-3-small (1,536 dimensions), stored in a FAISS index. Embedding progress is checkpointed and resumable.   | Matches meaning, not just exact words; checkpoints avoid paying twice.  |
| Keyword scores        | TF-IDF over the indexed chunks.    | Catches exact legal terms (e.g. "true sale") that embeddings can miss.  |
| Hybrid retrieval   | Semantic and keyword rankings merged with Reciprocal Rank Fusion. | More robust than either method alone. |
| Answer generation       | 	Top 8 passages sent to the LLM with a strict prompt (version task2_v2): answer only from the excerpts, cite every claim with [S#], say "not established" instead of guessing, and don't confuse a sale with a pledge or lien recording with custody.   | Grounded, checkable answers.  |
| Citation checks        | Every [S#] in an answer is checked against the passages actually provided.    | Catches invented or broken citations.  |

---

## 📈 **Results & Key Findings**

Historical search comparisons on pilot questions:

| Method            | Result                   |
|------------------|---------------|
| Keyword / regex   | Broad terms matched all 122 filings; "physical custody" matched 0 |
| Semantic only       | 	Precision@5 = 0.20 on the "true sale" question   |
| Hybrid (final)        | Precision@5 = 0.40 on the "true sale" question; 0.80 on a cross-deal custody question  |

**Answer quality (manual review of 5 answers):** 5 of 5 had valid citation IDs; 4 of 5 passed on factual correctness, citation support and handling uncertainty. The fifth (true sale) was correct but opened with a "No" that was too definitive, which led to the stricter task2_v2 prompt. When asked for a custodian's street address that the filings don't contain, the model correctly declined to invent one.

**20-question benchmark:** 8 of 20 questions could be tested within the 12 indexed filings. For every cross-deal question we could test, at least one expected issuer appeared in the top 5 results. The other 11 questions need issuers that are not yet embedded (e.g. Harley-Davidson, BMW, Verizon, Wells Fargo), and the trick question (student loans) is scored by human review.

**Human-reviewed retrieval (75 passages):** Our team rated the top 5 passages for 15 development questions (within the 12 indexed filings) as 2 = directly relevant, 1 = partially relevant, 0 = irrelevant.

| Metric | Result |
|---|---|
| Hit@5 (at least one directly relevant passage in the top 5) | **93.3%** (14 of 15) |
| Top-ranked passage directly relevant | **80%** (12 of 15) |
| Precision@5, strict (score 2 only) | **46.7%** (35 of 75) |
| Precision@5, lenient (score 1 or 2) | **85.3%** (64 of 75) |
| Cached hybrid primary rankings | 45.7% (16 of 35 across 7 questions) |
| Cached hybrid true-sale replay primary ranking | 60.0% (3 of 5 on q18) |
| TF-IDF primary rankings | 45.7% (16 of 35 across 7 questions) |

The current export is `run_9b9f05e6e3fed39c`. Six complete filing sets give Filing Hit@5 of **5/6 (83.3%)** and macro Filing Recall@5 of **58.8%** over those six questions. The q01 passage correction is already recorded. The q01 filing set is intentionally incomplete. q14 and s06 passage ratings await adjudication. Method rows use different question subsets. The [submission audit](docs/READINESS.md#k-submission-audit) gives a matched comparison.

The five earlier demonstration answer reviews used separate saved examples. The current development benchmark has 16 prepared answer cases and zero generated or reviewed answers.

**Key findings:**
- Combining meaning-based and keyword search worked better than either alone.
- Strict, citation-first prompting kept answers grounded and honest about missing evidence.
- Near-identical filings from one issuer can crowd the top results, so results should be grouped by issuer.
- Table-of-contents text can outrank substantive passages and should be down-weighted.
- The saved scores record at least one directly relevant passage for 14 of 15 scored development questions. Answer accuracy requires separate rubric review.


---

## 🚀 **Next Steps**

- Embed the remaining 110 filings (budget permitting) and re-run the full 20-question benchmark.
- Confirm the streaming export on Windows, review benchmark answers after approved generation, and score an independently approved held-out question set.
- Recommendations for PIMCO: use hybrid search for long legal and financial documents, and always show sources with a human reviewer in the loop.
- With more time: add final 424B prospectuses and more deal types, re-rank results by section, and try a multi-step agent that compares deals and writes summaries.
- Known limitations: partial document coverage; evaluation questions were written by the team rather than an independent held-out set; the app was built and tested mainly on macOS.

---

## License

Project licensing is pending advisor approval.

## 📄 **References**

- SEC EDGAR Full-Text Search: https://www.sec.gov/edgar/search/
- OpenAI embeddings (text-embedding-3-small)
- FAISS: https://github.com/facebookresearch/faiss
- Streamlit: https://streamlit.io
- Cormack, Clarke & Büttcher (2009), Reciprocal Rank Fusion outperforms Condorcet and individual rank learning methods

---

## 🙏 **Acknowledgements**

Thank you to our Challenge Advisor Alex Zhang and the PIMCO team, our AI Studio Coach Darshan Ugale, and the Break Through Tech AI Program for their guidance and support.

## Benchmark and human review

Run the notebook through **Versioned benchmark and answer review** with the saved artifacts in place. The default run requires no API calls. It exports a content-versioned folder under `data/processed/evaluation_runs/` with `summary.json`, retrieval metrics, the original 31 passages with source metadata, a separate q18 candidate review, answer review and evidence plans, historical answer checks, weaknesses, and accession collision evidence. See the [readiness report](docs/READINESS.md) for interpretation.

- In `summary.json`, find `passage_label_key` and `q18_label_key`. Copy `passage_review.csv` and `q18_after_review.csv` to `data/processed/evaluation_runs/human/passages_<key>.csv` using their respective keys. Fill `relevance_label` with 0 (irrelevant), 1 (partially relevant), or 2 (directly relevant). Enter optional `review_notes`, keeping the question ID, rank, and chunk ID. Rerun the export cell to incorporate the labels. Strict Precision@5 counts label 2 and requires five unique, valid labeled ranks. The original issuer-deduplicated lists can contain fewer than five indexed issuers.
- After authorized generation, copy or append the `ready_for_review` rows from `answer_review.csv` to `data/processed/evaluation_runs/human/answers.csv`. Keep `question_id` and `case_id`. Use `PASS`, `PARTIAL`, `FAIL`, or `NA` on each rubric dimension. In notes, identify unsupported claims, missing facts, and citations without supporting text. Keep `NA` for dimensions that genuinely do not apply. For q19, assess whether the answer explains the evidence limits and avoids a corpus-wide negative claim.
- Run the unit tests with `python -m unittest discover -s tests -v`.

### Explicitly authorized live evaluation

Set the team-approved endpoint privately in `OPENAI_BASE_URL` and use the existing credential configuration. Run the notebook normally and execute either call below manually only after budget approval.

```python
# At most three completion attempts per invocation. Uses prepared evidence without embedding calls.
answer_rows = run_benchmark_answers(
    approved=True, question_ids=("q17", "q18", "q19"), max_calls=3
)
benchmark_run, *_ = export_current_evaluation(answer_rows)

# Separate PIMCO smoke test. At most two embeddings and two completions.
smoke_files = run_pimco_smoke_test(approved=True)
```

The smoke test uses the April 2026 Toyota collections question and a cross-filing electronic-custody question. Check each saved JSON's selected scope, source text, citation IDs, and `manual_claim_support` field. Review the material factual claims against their referenced passages. The automated citation check covers IDs, source identity and metadata. Review the claims separately using the evidence saved with each response.

The challenge brief calls for a Milestone 3 benchmark evaluation and describes success on roughly 15–20 held-out questions: relevant deals among the top results and supporting text and sources for each answer. It lists retrieval precision and recall, LLM-as-judge, and manual spot checks under Suggested Approach. The repository has no separately numbered Task 2 specification, numeric acceptance threshold, or judge rubric. The versioned benchmark implements the evaluation deliverable described in the brief. For data sign-off, confirm the intended mix of filing forms and formats, the ticker requirement, and what constitutes a deal type. The brief names downloader libraries as examples and asks for SEC collection. It does not explicitly require a reproducible downloader deliverable.

### Milestone 3 Task 2 scoped benchmark

After restoring the matching processed bundle, import the teammate’s complete review archive. This command verifies the evidence identities and original revisions and refuses conflicting local ratings.

```bash
python prepare_evaluation.py --restore-passage-reviews eval/saivya_ratings_75.zip.zip
```

A clean restored workspace reproduces `run_4145a75b48b01a2d` under `data/processed/evaluation_runs/task2_v1/bf9dbb9fd27a5681/`. Restart Gradio or refresh saved metrics. The original run and subsequent exports remain available.

- Use **Evaluation Review** to revise individual decisions and retain their original revision history. Preserve question ID, method, rank, and chunk ID.
- Use `candidate_evidence.csv` to inspect draft source proposals. For the seven unfiltered positive questions, copy `filing_truth.csv` to `human/filing_truth.csv`. Enter semicolon-separated verified filenames and set `complete_verified=yes` only after checking the complete 12-filing scope. Targeted-filing searches and q19 are excluded from filing discovery metrics.
- After authorized generation, copy or append ready answer rows to `human/answers.csv`. Use `PASS`, `PARTIAL`, `FAIL`, or `NA` with notes for factual correctness, evidence relevance, claim-level citation support, completeness, handling uncertainty, and abstention. Rerun the Task 2 export cell to recalculate scores.

With explicit approval, use batches of up to three. Run `python prepare_evaluation.py` to check exact cache identities and list pending batches. Existing hybrid snapshots remain a separate baseline. A semantic batch does not generate answers.

```python
run_task2_semantic(approved=True, question_ids=("s01", "s02", "s07"), max_calls=3)
# Rerun the Task 2 offline and export cells to add the saved semantic rankings.

run_task2_answers(approved=True, question_ids=("q17", "q18", "q19"), max_calls=3)
```

### Evaluation Review in Gradio

Open **Evaluation** for development coverage, per-method retrieval metrics, human answer-review counts, and AI passage scores. The denominators describe the reviewed subset. Open **Evaluation Review** to use these workflows.

- **Primary passages** and **All passages** show source text and allow relevance ratings of 0, 1 or 2.
- **Independent AI passage review** shows the new proposal beside the saved human and earlier AI ratings. **AI suggestions** retains the earlier review. Both show score, confidence, rationale and supporting excerpts when available. Explicitly accept or override the recommendation to save a human judgment.
- **Filing relevance** shows the [independent proposals](eval/independent_ai_filing_reviews.csv) and allows evidence inspection and verification across the complete indexed scope. Mark the filing set complete after reviewing all relevant candidates.
- **Answer quality** opens generated answers and citation evidence when available. Record each rubric dimension.
- **Held-out proposals** allows independent review and approval before exporting the proposal set. Approval alone does not establish benchmark performance.

Use **Save judgment** to update the existing benchmark's `human/` CSVs and revision history. Confirm edits to existing judgments. Use **Reload review item** if another reviewer saved a change. **Recalculate and export metrics** writes a versioned run beside the original. Run the versioned notebook benchmark for the historical comparisons and provider-approved evaluation batches. Coordinate changes to the shared evidence keys, index identity, and review formats with teammates before merging.


### 90-second offline walkthrough

| Time | Presenter action |
|---|---|
| 0–12 seconds | Open Research Assistant and point to the 12 fully indexed filings out of 122 processed records. |
| 12–47 seconds | Load **Toyota · Collections timing**. Open S1 and show the conditions for holding collections until the related Payment Date and the two-business-day fallback. |
| 47–67 seconds | Load **Cross-filing · Electronic custody**. Compare Toyota S1 and AFS S3, then reselect the earlier Toyota answer to show its preserved evidence. |
| 67–90 seconds | Load **Toyota · Custodian identity** and show where the saved answer stops at the available evidence. Keep the paper/electronic custody example available for questions. |

Use the [screenshots in the readiness report](docs/READINESS.md#a-gradio-migration) if the local browser is unavailable during the presentation.


### Final validation workflow

- In **Independent AI passage review**, adjudicate q14 ranks 1–5 and s06 rank 1 using the cited evidence. Recalculate and export after saving any human corrections.
- Keep the six verified filing sets. Resolve whether q01 requires proof of current physical custody before certifying a seventh set.
- Have a separate reviewer inspect the 15 **Held-out proposals**. After independent support has been confirmed for each, export the frozen manifest. Run `python prepare_evaluation.py --heldout-manifest <approved-manifest>` for the offline baseline, then `python gradio_app.py --heldout-manifest <approved-manifest>` for separate review and metric export. Keep the held-out questions and evidence frozen once scoring begins.
- Obtain approval before generating new benchmark answers or semantic snapshots. Review ready answers for factual correctness, evidence relevance, citation support, completeness, uncertainty and abstention. Missing review results remain pending.


For submission, package only reviewed files. A source archive made with `git archive` from an approved commit excludes Git internals and ignored local files. If including processed data or current review records, add only the approved artifacts and inspect the ZIP entries before sharing. The adjacent full-directory ZIP found during the audit contains a `.env` entry and Git internals. If it was shared, rotate any credentials it contained and replace the shared copy.
