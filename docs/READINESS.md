# ABS Surveillance migration and readiness report

Updated December 6, 2026

The Gradio application is ready for the four saved offline demos. The development benchmark has rankings for 16 questions and 75 AI passage suggestions. The consolidated review contains 83 human judgments, including all 75 primary passages. The workspace has six complete filing truth sets and zero generated benchmark answers. Independent held-out accuracy and live endpoint behavior remain open.

## A. Gradio migration

| Area | Delivered |
|---|---|
| Research Assistant | Multi-turn transcript of standalone questions, saved examples, a new-conversation control, queued submissions, clear errors, and answer labels for saved, cached and live results. The 65/35 workspace uses a separate transcript heading, generous message spacing, a selected-response header and distinct cited and additional passage cards. |
| Supporting evidence | Expandable original passages, source IDs, filing names and dates, SEC links, cited and additional passage groups, and unresolved citation messages. Earlier answers remain selectable after scope changes. |
| Prospectus Explorer | All 122 processed records, issuer and accession search, issuer/year/form/index-status filters, filing metadata and SEC links, and a handoff to research for complete filings. |
| Evaluation | Development coverage, human-reviewed primary and per-method results, answer rubric scores, gold and candidate overlap, AI passage metrics, and gaps in semantic, answer and held-out coverage. |
| Evaluation Review | Primary and all passage queues, confidence and flag filters, explicit AI acceptance and override, full-scope filing checklists, generated answer review, independent held-out approvals and an isolated review workspace, metric recalculation and immutable export. Existing human CSV paths and revision records are shared with Streamlit. |
| Launch and handoff | Loopback-only Gradio launcher and offline default. Legacy Streamlit remains available. Its individual Overview page was folded into coverage and navigation. No standalone Gradio live embedding, answer generation, or fresh AI judging was run during validation. |

[Research Assistant at 1440 × 1000](screenshots/research-desktop.png) · [Research Assistant at 1200 × 900](screenshots/research-laptop.png) · [Prospectus Explorer](screenshots/explorer-laptop.png) · [Evaluation](screenshots/evaluation-laptop.png) · [Evaluation Review](screenshots/evaluation-review-laptop.png)

Offline demo fallback images [Toyota collections timing](screenshots/research-desktop.png) · [Toyota paper and electronic custody](screenshots/demo-paper-custody.png) · [Cross-filing electronic custody](screenshots/demo-cross-filing-custody.png) · [Unknown custodian identity](screenshots/demo-insufficient-evidence.png)

New files are `gradio_app.py`, `gradio_review.py`, `tests/test_gradio_app.py`, `tests/test_notebook_preprocessing.py`, this report and its screenshots. Updated files are `README.md`, `prospectus_backend.py`, `prospectus_evaluation.py`, `prospectus_review.py`, `evaluation_review_page.py` and the notebook’s Milestone 1 preprocessing cell. The existing pinned Gradio dependency suffices. Streamlit remains in the requirements for the legacy app. This follow-up adds `prepare_evaluation.py`, `tests/test_evaluation_preparation.py` and the [Task 2 report](../eval/MILESTONE3_TASK2_REPORT.md). It updates both Gradio modules, `prospectus_review.py`, `prospectus_task2.py`, the Gradio test fixture, dependency annotations, the README and this report with refreshed screenshots. The original ZIP, FAISS files, raw filings and evaluation run were retained.

## B. Full project health audit

| Component | Status | Evidence | Issue | Priority |
|---|---|---|---|---|
| Corpus integrity | PARTIALLY WORKING | 122 raw HTML records, 121 distinct file hashes, 129 manifest rows, all 122 records matched. The two January 14, 2026 Bridgecrest filenames are byte-identical and reference accession `0001104659-26-003790`. | The same accession was retained under two entity records. Confirm the intended unit of analysis before deduplication or indexing. | P1 |
| Manifest provenance | WORKING | `validate_manifest` resolved all five filename/accession collisions. Two Verizon covers matched their retained series and Class B amounts. Three American Express files matched unique primary-document markers. Every processed record’s accession, date and SEC URL matched the selected manifest row. | This checks retained local metadata and files. Independent EDGAR re-download was outside the offline test. | P2 |
| Parsing and chunking | WORKING | The offline notebook processed all 122 raw HTML files with zero empty text or missing dates, deal names, CIKs or SEC URLs. Three raw filings were also checked directly against the retained text. All 42,283 chunks had unique IDs, sequential per-file positions, exact character slices in `abs_index.csv`, consistent accession/date/URL and at most 500 words. | Legal tables and layout are flattened. No table extraction metric is available. | P2 |
| FAISS and source mapping | WORKING | `ProspectusBackend` loaded 2,808 × 1,536 vectors. Norms ranged from 0.9999998 to 1.0000001. Archive hash, row-order hash and vector count passed. All 224 saved Task 2 passage rows matched original chunk text and filing URL. | Provider embedding identity was checked through saved checkpoint metadata and replay, with no new embeddings generated. | P1 |
| Index coverage | PARTIALLY WORKING | 12 complete filings, 1 partial and 109 unindexed. American Express July 11, 2024 contains 169/235 vectors. Both related Bridgecrest records are outside search coverage. | Search conclusions apply to the 12 complete records, a small subset of the corpus. | P1 |
| Keyword and regex retrieval | WORKING | Notebook search supports year, form, keywords, regex and snippets. Task 2 contains 128 plain TF-IDF passage ranks. q17 plain TF-IDF found 0/1 known gold at 8. | Broad terms and contents pages surface generic matches. | P1 |
| Semantic and hybrid retrieval | PARTIALLY WORKING | Real vectors, scoped TF-IDF and RRF were exercised with a controlled query vector. Saved hybrid data includes 64 ranked passages. The true-sale supplement moved q18 from 0/4 to 4/4 known gold at 8 in the development replay. | Exact scoped semantic exports are pending for this benchmark. New provider query embeddings and live ranking quality are unverified. q18 is development evidence. | P1 |
| Scope and cross-filing retrieval | WORKING | Actual-index tests restricted results to Toyota or distinct complete filings. Saved custody demo returned eight distinct filings. Toyota S1 and six dated AFS passages support electronic contract control arrangements. | Six AFS filings use similar language and can crowd out issuer diversity. American Express S2 discusses insolvency and is cited as a limit on the result. | P1 |
| Prompt and answer generation | PARTIALLY WORKING | `task2_v2` prompts with filing-scoped excerpts, citation IDs, uncertainty and distinctions between sale, pledge, title and custody. Mocked completions verified request construction, caching and limits. | Provider compatibility, latency and new claim-level support require approved live checks. The historical true-sale answer opens with an overdefinitive “No.” | P1 |
| Citations and abstention | WORKING | Four saved demos had resolved citation IDs and correct source mappings. Toyota S1 establishes conditional Payment Date timing and a two-business-day fallback. The custodian identity demo abstains on the exact name and address. The saved cross-filing S3 date was corrected against its source. | Historical samples establish demo behavior. General factual accuracy still requires independent review. | P1 |
| Offline examples and cache | WORKING | All four requested demos loaded in Chrome. Exact-scope cache integration test reused a result at the session cap with zero retrieval calls. Offline misses return a safe error. | Availability of cached custom questions depends on the restored cache and exact request identity. | P2 |
| Development benchmark | PARTIALLY WORKING | The broad question bank has 20 rows. The current scoped export ranks 16/16 development cases, including 15 positive cases and q19 abstention. It contains 224 passage rows across four methods. | Only q17 and q18 have existing gold in the scoped rank-comparison table. Other overlap figures use candidate proposals. s07 has 0/1 candidate matches in the top eight. | P1 |
| Human retrieval and filing truth | PARTIALLY WORKING | 75/75 primary ratings and 6/7 verified filing sets. Precision@5 is 35/75 (46.7%) and Evidence Hit Rate@5 is 14/15 (93.3%). | Adjudicate q14 and s06 passage labels. q01 filing truth remains unresolved. | P1 |
| AI passage suggestions | WORKING | `eval/ai_passage_reviews.csv` joined one-to-one to all 75 positive primary top-five rows by exact evidence identity. The mean AI Precision@5 was 52% over 15 questions, counting only score 2 as directly relevant. Source excerpts matched and 19 items were flagged for review. | AI results describe passage relevance. Independent correctness needs human judgment. | P1 |
| Answer quality benchmark | PARTIALLY WORKING | 16 ready-to-run plans, 0 generated Task 2 answers and 0 scored dimensions. The five historical manual pilot reviews remain in `task2_answers/task2_manual_evaluation.csv`. | No new approved completions or human answer review of the scoped benchmark. Historical pilot scores are preliminary. | P1 |
| Independent held-out evaluation | MISSING | Fifteen team-authored proposals are present. Separate approval, frozen-manifest TF-IDF ranking, passage/filing/answer review and metric export passed an isolated fixture test. Export refused an unapproved set in Chrome. | Independent approval, an untouched evaluation run and scored results are outstanding. | P1 |
| Research and navigation | WORKING | Chrome tested all four demos, multi-turn source selection after scope change, reset, offline error, Explorer filters and return to research. Both laptop and desktop viewports were checked. | Questions are independent. Carrying earlier turns into retrieval would change answer behavior and needs separate validation. | P2 |
| Review and exports | WORKING | Gradio review tests use actual benchmark evidence. A disposable copy with 14/75 ratings loaded and validated all 75 primary passages. Revision and recalculation succeeded with audit records. | The authentic branch upload is restored. The original crash trace is unavailable. The available Streamlit build passed the 14/75 reproduction attempt and rank change. | P1 |
| Setup and dependencies | PARTIALLY WORKING | Local macOS with Python 3.13.9 and Gradio 6.32.0 ran the suite and Chrome. Installed dependency check found no conflicts. The supplied ZIP passed CRC and its core checkpoint files matched the active bundle byte-for-byte. | Most dependencies remain unpinned. Fresh installs on Windows, Linux and Python 3.12 were not exercised here. | P1 |
| API safeguards and local security | WORKING | Local app starts offline and requires a launch opt-in and per-submission consent for new calls. Cache identity includes scope and checkpoint version. Session cap test covered three uncached attempts, no retries. Handlers are private, the launcher binds to 127.0.0.1, and the Gradio file route returned HTTP 403 for `.env`. The credentials file is gitignored. | Provider credentials, network and quotas were outside this offline verification. | P1 |
| Performance and reproducibility | PARTIALLY WORKING | Local artifact startup and both viewport walkthroughs completed. Integration tests replay source mapping and evidence against the supplied cache and index. | No formal load or concurrent-browser latency benchmark. Routine review is designed for local use. | P2 |

## C. Milestone completion checklist

The requirement language comes from [Challenge Project Overview](../Challenge-Project-Overview.md) and [Getting Started for Fellows](../Getting-Started-for-Fellows.md). `SME_Feedback.md` contains no substantive feedback. Local branch history identifies Milestone 3 Tasks 1 and 2, while the challenge brief describes the UI and evaluation collectively. The available `origin/main`, `origin/mahi/milestone-3` and `origin/saivya/milestone-2` refs include teammate ratings under `eval/human/` and an empty `ST_passage_rating` file. They contain no separately numbered Task 3 or Task 4 rubric. Obtain official task descriptions, acceptance criteria, assigned owners and any teammate branch or deliverable links.

| Milestone and requirement | Implementation and evidence | Status | Missing work and next action | Priority |
|---|---|---|---|---|
| M1 · Collect SEC ABS prospectuses | 122 local HTML records matched to the SEC manifest and compiled into a searchable collection. | PARTIALLY WORKING | The brief specifies 424B filings and PDF extraction. Confirm acceptance of the retained 424H HTML corpus with the advisor. Resolve the two Bridgecrest entity records. | P1 |
| M1 · Extract text and build index table with deal, ticker, filing and text | Notebook parses HTML. `abs_index.csv` includes deal name, filing metadata, accession, CIK, URLs and normalized text. Chunk slices and sample extraction verified. | PARTIALLY WORKING | Confirm ticker handling and a deal taxonomy. There is no ticker field in the processed index. | P1 |
| M1 · Basic keyword/regex and metadata filtering | Notebook `search_filings` exposes phrase/regex and year/form scope, with matching snippets. Explorer filters metadata. | WORKING | Confirm whether advisor expects a distinct ABS collateral/deal-type filter. | P2 |
| M2 · Embeddings and semantic retrieval | Existing FAISS checkpoint uses 2,808 OpenAI embeddings. Source mapping, hybrid fusion, filtering and replay were tested. | PARTIALLY WORKING | Perform approved semantic smoke test if needed. Agree on target filing coverage before indexing additional documents. | P1 |
| M2 · Short LLM answer with citations to supporting deals | Four supported saved demo answers and dated sources. `task2_v2` generator and request caps verified with stubs. | PARTIALLY WORKING | Verify the approved provider and review new answers claim by claim. | P1 |
| M3 Task 1 · Lightweight UI, based on the repository’s mapping | Gradio interface verified in Chrome. Streamlit fallback retained. | WORKING | Rehearse the offline walkthrough on the presenter’s laptop. | P0 |
| M3 Task 2 · Test-question evaluation, based on the repository’s mapping | 16-case development run, saved gold/candidate comparisons, review tools and 15 proposed held-out questions. | PARTIALLY WORKING | Verify passage and filing truth, review answer quality, independently approve and score the held-out set. | P1 |
| M3 Task 3 · Official task definition unavailable | Existing Gradio evaluation and review use the versioned artifact contract. | NOT VERIFIED | Request the official description and teammate branch, then reconcile evaluation readers and writers. | P1 |
| M3 Task 4 · Official task definition unavailable | Gradio demo and handoff are present. | NOT VERIFIED | Request the official description and teammate branch, then reconcile the shared UI entry point, notebook exports and documentation. | P1 |
| Cross-milestone · GitHub Projects planning board | The challenge brief and fellow guide request a board. Local repository files cannot establish its status. | NOT VERIFIED | Confirm board ownership and weekly task coverage with the team. | P2 |
| Optional stretch · Multi-step agent, automatic answer checker or cross-deal summarization | Cross-deal custody summary demonstrated. AI suggestions cover passage relevance. | PARTIALLY WORKING | Agent and automatic answer-checker are optional. Defer until required evaluation is complete. | P2 |

If teammates are working on Tasks 3 or 4, coordinate `task2_v1` question IDs, checkpoint digests, passage keys and human review schemas. Changing tokenizer/chunk order, candidate evidence, passage ranks or source text can invalidate existing judgments. Keep held-out exports separate from development artifacts.

## D. Bugs found and fixed

| Finding | Cause and fix | Regression evidence |
|---|---|---|
| Cross-filing saved answer mislabeled AFS S3 | Historical answer text said January 5, 2025. The matching S3 chunk is filed January 6, 2025. The loader corrects the known wording after verifying the source. The original JSON stays intact. | `test_saved_demos_grounding_and_old_evidence` checks the corrected date, source scope, citations and evidence text. |
| Saved examples could load passages outside their advertised scope | The old loader checked the index lookup but did not require complete filings or enforce a single-filing example’s scope. The loader now checks both. | The demo regression verifies that all single-filing sources match and the cross-filing example resolves distinct filings. |
| Windows import failed on `fcntl` | The shared evaluation module imported a Unix-only module unconditionally. Windows uses a byte-range advisory lock. Unix continues using the existing lock files and flock protocol. | Existing save/revision/export tests passed on macOS. Windows runtime verification is pending. |
| Transcript clear could leave independent evidence state | Gradio provides a built-in chat clear control. It now shares the new-conversation handler and preserves the API attempt counter. | App wiring, malformed cached-answer handling and the reset callback are covered in the Gradio integration tests. Chrome verified the new-conversation reset. |
| Passages crash after 14/75 | The original exception was unavailable. The judgment discrepancy was traced to the branch upload and ZIP layout. Streamlit’s matching workflow opened successfully with 14 disposable ratings and survived a rank change. Gradio validates the passage against the loaded checkpoint, handles stale or missing review items, and keeps its review form state scoped to the selected item. | `test_review_at_fourteen_and_explicit_override_with_audit` opens all 75 passages with a disposable 14-rating history, exercises conflicts and verifies exported files. |
| Notebook preprocessing crashed on filing-date conversion | A focused traceback showed pandas 2.2.2 crashing in its nanosecond datetime conversion on Python 3.13. The notebook parses ISO dates with the Python standard library. It also counts words without materializing corpus-wide token lists. | `test_word_counts_and_iso_dates` covers valid and missing dates, a malformed date, Unicode whitespace and a long filing-sized input. The full offline notebook replay passed. |
| Stale README launch and broken report links | README named Streamlit as primary and linked to missing Markdown reports. Setup now uses Gradio and links to this report. | CLI launched and screenshots were taken against the same installed Gradio version listed in requirements. |

## E. Missing work

| Needed for | Work | Priority |
|---|---|---|
| Final presentation | Restore the bundle on the presentation laptop and rehearse the four example turns and source inspection. Use the restored snapshot’s review denominators. | P0 |
| Final presentation | If live generation is required, get PIMCO approval and run a bounded smoke test. | P0 conditional |
| Milestone completion | Complete passage relevance and filing truth review. Approve an independent held-out set and score retrieval and supported answers according to the brief. | P1 |
| Milestone completion | Get the numbered Task 3/4 descriptions and any separate SME notes. Confirm M1 form, format, ticker and deal-type expectations. | P1 |
| Milestone completion | Review ready answers after approved generation. Report explicit counts for AI suggestions, human labels and independent results. | P1 |
| Optional | Increase index coverage under a separately approved budget. Check issuer diversity, genre and layout noise, and citation support on development queries. | P2 |
| Optional | Assess conversation-aware retrieval, pinned dependencies and cross-platform CI in a separate change. | P2 |

## F. Test results

| Check | Result |
|---|---|
| Original automated suite | 17 passed. |
| Final automated suite | 35 passed, 0 failed on macOS with Python 3.12. Tests cover ZIP recovery, conflict preservation, streaming export compatibility, filing review gates, and isolated held-out evaluation. |
| macOS Chrome | Passed at 1440 × 1000 and 1200 × 900. All four demos, status filtering, research handoff, prior evidence after scope change, reset, offline misses, SEC cite targets, review navigation, the 12-filing checklist and unapproved held-out export rejection were checked. A separate temporary browser run verified the 14/75 state, guarded AI acceptance, override, reload and metric export. No JavaScript exceptions. |
| Notebook replay | All offline code cells ran through raw HTML preprocessing, saved retrieval replay and benchmark export in a disposable clone. The Task 2 export reproduced the same identifier and all 16 ranked cases. The dependency-install cell was skipped because dependencies were already installed. |
| Offline data and demos | Validated ZIP core files, all 42,283 chunks and all 224 scoped replay passages. Four requested saved answers displayed and their key passages were inspected. |
| API requests | Zero live PIMCO/OpenAI requests. Existing embeddings were reused. Provider behavior was mocked where needed. |
| Unverified | Windows and Linux runtime, provider availability and latency, new answer quality, independent held-out accuracy, and current external SEC link availability. |

## G. Recommended next steps and owners

| Order | Owner | Action and completion evidence |
|---|---|---|
| 1 | Presenter | Rehearse the four demos from a restored bundle. Confirm the 12-filing scope disclosure and select a prior answer after changing scope. |
| 2 | User and team lead | Back up the recovered human inputs and revision logs. Locate the Task 3/4 materials and confirm teammate ownership. |
| 3 | Teammates and independent reviewer | Review primary passages and filing truth. Independently approve or revise the 15 held-out proposals and preserve the approved manifest before ranking. |
| 4 | PIMCO approval and evaluation owner | If authorized, run the bounded endpoint smoke test, then use the existing capped notebook batches for missing semantic rankings or answers. |
| 5 | Evaluation teammate | Recalculate and export immutable metrics, review answer claims, and report reviewed denominators and held-out results for handoff. |
| 6 | User and challenge advisor | Confirm corpus scope and milestone acceptance. Decide whether more embeddings or collateral sectors are needed after the presentation. |


## H. Corpus sign-off

- **Filing form and format.** The challenge asks for SEC 424B filings and PDF text extraction. The retained manifest and raw file names identify all 122 records as 424H HTML. The notebook reads these assets with BeautifulSoup and extracts searchable text and metadata. This meets the functional search, snippet and provenance goals for the retained corpus. Alex Zhang should confirm whether preliminary HTML coverage meets the form and format requirement or whether final filings and a PDF extraction test are needed.
- **Ticker requirement.** The milestone names ticker in its index-table fields. The current index has deal/entity name, CIK, accession, date, primary-document name and SEC URL. Ask whether the expected ticker identifies the sponsor, depositor, issuer or traded security. If required, add a separately sourced mapping keyed by the confirmed role and stable identifier, with provenance, verification date and explicit missing values. Preserve existing chunk identity.
- **Bridgecrest records.** The January 14, 2026 records share accession `0001104659-26-003790`, primary document `tm2533696d1_424h.htm` and exact HTML bytes. Their paths use different CIKs. The cover identifies the trust, CIK `0002101434`, as issuing entity and Bridgecrest Auto Funding LLC, CIK `0001974820`, as depositor. These are distinct entity records for one source document. Ask the advisor to confirm a document-centric index with both roles retained before deduplicating future embeddings or changing coverage counts.

The [README benchmark workflow](../README.md#milestone-3-task-2-scoped-benchmark) records the restoration command, review steps and pending authorization.

## I. Independent AI retrieval evaluation

The full development review now has 75 independent AI passage proposals and 84 filing decisions across seven questions and all 12 indexed filings. The AI results are 44.0% passage Precision@5 and 73.3% evidence hit rate across 15 questions. Filing hit rate is 83.3% and macro recall is 58.8% across six complete positive proposals. q01 remains uncertain. The consolidated human progress is 75/75 primary passages and 6/7 complete filing sets. Chrome previously verified the independent review controls. [Review results, evidence and approval steps](../eval/INDEPENDENT_RETRIEVAL_REVIEW.md)


## J. Final validation and reproduction

This section records the December 3 archive import. Section K gives the current saved results.

The canonical Gradio review inputs are under `data/processed/evaluation_runs/task2_v1/bf9dbb9fd27a5681/human/`. The teammate archive `eval/saivya_ratings_75.zip.zip` carries 83 human rows and 84 original revision records. All 22 overlapping rows matched the live CSV exactly. The import added 61 rows, checked the question/method/rank/chunk key and source fingerprint against the active evidence, and preserved the original history. A repeat import added zero rows. The clean-workspace test regenerated `run_4145a75b48b01a2d` and matched every exported file byte-for-byte to `eval/pimco_evaluation_results.zip`. The benchmark uses the 12 complete filings out of 122 processed.

| Human development metric | Recorded result |
|---|---|
| Precision@5 | 36/75 = 48.0% across 15 scored questions |
| Evidence Hit Rate@5 | 15/15 = 100.0% |
| Filing Hit Rate@5 and Filing Recall@5 | Pending, with 0/7 complete human filing sets |
| Answer quality | Pending, with 0/16 generated answers |
| Independent held-out retrieval | Pending, with 0/15 proposals approved |

The recorded q01 rank 2 score of 2 is flagged in Gradio. The American Express passage discusses book-entry investor certificates and definitive paper delivery. If a human changes only this score to 0, Precision@5 would become 35/75 (46.7%) and evidence hit rate would become 14/15 (93.3%). These are conditional figures. All five recorded q14 positives should also be checked alongside the filing review, because the independent review found explicit predominantly prime descriptions in those retrieved passages.

The streaming digest matches the earlier canonical JSON digest. CSV output and the historical answer-plan export now stream serialization instead of building full-size duplicate strings. Existing exports stay immutable. Large parsed input and evidence tables still reside in memory. Evaluation readers explicitly decode UTF-8 for compatibility with Windows default encodings.

See the [final validation workflow](../README.md#final-validation-workflow) for filing adjudication, held-out approval, and API-gated answer review. The independent proposals and synthetic test fixtures do not feed the saved human metric inputs.

Final Chrome validation showed 75/75 ratings, the q01 dispute flag, all seven 12-filing matrices, pending answers, and the 0/15 approval queue. Windows runtime was unavailable. No paid API calls or embedding generation were performed.


## K. Submission audit

### Current baseline and reproduced results

The current development run is `run_9b9f05e6e3fed39c`. Recalculating it with a temporary copy of the current human inputs reproduced the same identifier and files byte-for-byte. All 75 primary judgments and six verified filing sets entered their respective denominators. q01 remains outside filing metrics. q19 remains outside positive retrieval metrics.

| Human development metric | Before audit changes | After audit changes |
|---|---:|---:|
| Passage Precision@5 | 35/75 (46.7%), 15 questions | 35/75 (46.7%), 15 questions |
| Evidence Hit@5 | 14/15 (93.3%) | 14/15 (93.3%) |
| Filing Hit@5 | 5/6 (83.3%) | 5/6 (83.3%) |
| Filing Recall@5 | 58.8% macro over six verified sets | 58.8% macro over six verified sets |

### Required human adjudication

| Question and rank | Filing and passage | Saved → proposed | Evidence and reason |
|---|---|---:|---|
| q14 hybrid 1 | AFS 2025-01-06 · `0001193125-25-002125_5bcf3f4681_chunk_104` | 2 → 1 | The pool is expressly predominantly prime. |
| q14 hybrid 2 | AFS 2025-10-23 · `0001193125-25-248485_4074f36c93_chunk_89` | 2 → 1 | The filing distinguishes its predominantly prime securitization from the sponsor portfolio. |
| q14 hybrid 3 | AFS 2026-04-03 · `0001193125-26-142046_331464f52f_chunk_88` | 2 → 1 | The subprime discussion concerns broader delinquency experience. The specific pool is predominantly prime. |
| q14 hybrid 4 | AFS 2025-07-03 · `0001193125-25-155549_63714c78a0_chunk_105` | 2 → 1 | The passage expressly describes a predominantly prime securitization. |
| q14 hybrid 5 | AFS 2026-07-02 · `0001193125-26-294517_4e557fbf49_chunk_88` | 2 → 1 | The sponsor-wide portfolio discussion includes subprime contracts. The filed pool is predominantly prime. |
| s06 TF-IDF 1 | AFS 2025-01-06 · `0001193125-25-002125_5bcf3f4681_chunk_145` | 2 → 0 | The control clause is real. The January 2025 filing is outside Toyota April 2026 and AFS May and June 2024. |

The q14 qualifying May 15, 2024 AFS filing states its trust property consists primarily of contracts made to subprime borrowers in `0001193125-24-139394_6460085a42_chunk_36`. That chunk is hybrid rank 6 and TF-IDF rank 1. The five hybrid passages are useful **exclusion evidence**, so the existing score of 1 can capture their partial relevance. Scoring currently counts every accepted 2 as a hit. It cannot distinguish positive and exclusion evidence by itself, which explains the 100% saved passage Precision@5 alongside a 0% filing hit. s06 rank 2 still directly supports one named deal. The verified filing sets already encode both questions correctly. If all six proposed passage changes are approved, Precision@5 becomes 29/75 (38.7%) and Evidence Hit@5 becomes 13/15 (86.7%). Filing denominators and results stay the same. These are conditional figures.

### Matched offline retrieval experiment

Use the current export's `passages.csv` and `filing_truth.csv`. Select q02, q05, q09, q10 and q14, the five complete filing sets with both methods present. For each method sort by passage rank, deduplicate by filing preserving first occurrence, and take five. For the fixed-budget variant prepend the first TF-IDF filing to the hybrid list, deduplicate and take five. In the wider variant take up to eight distinct filings from the saved eight hybrid passages. Score against the same five verified sets.

| Variant | Filing hit | Macro filing recall | Passage P@5 / evidence Hit@5 |
|---|---:|---:|---|
| Saved hybrid @5 | 4/5 (80%) | 57.3% | 15/25 (60.0%) / 5/5 under recorded ratings |
| Saved TF-IDF @5 | 5/5 (100%) | 79.1% | Pending, incomplete comparable passage labels |
| Hybrid with one lexical filing reserved @5 | 5/5 (100%) | 77.3% | Pending, changed passages require review |
| Saved hybrid @8 | 5/5 (100%) | 79.3% | Different filing cutoff |

The q14 positive survives fusion and fails the top-five cutoff. The rank-1 TF-IDF result puts it inside that cutoff. Live hybrid uses separate top-50 chunk lists, RRF, then first occurrence per filing for a cross-filing answer. Similar filings can consume both candidate slots and final filing slots. TF-IDF passage replay can produce several hits from one filing. The five-question pilot lacks comparable passage labels, uses development evidence and gives the wider variant a different cutoff. Production ranking therefore stays fixed. Score a separately approved held-out set before adopting a new candidate policy. Boolean date/deal filters would help if exact filing scope is provided, but benchmark questions typed in natural language do not currently enforce that list in retrieval.

### Verified defects and safe changes

| Severity | Area | Finding and change |
|---|---|---|
| Critical | Submission ZIP | The adjacent full-directory ZIP contains `.env` and 587 Git-internal entries. The file is ignored and absent from tracked paths and the two evaluation ZIPs. A filename-only and common-pattern scan found no tracked match in the inspected sources. Replace the adjacent ZIP before sharing. If it has been shared, rotate any credentials it contained. Secret values were not inspected. |
| High | Label interpretation | q14 conflates positive and exclusion evidence, and s06 uses a different filing date at rank 1. The proposed corrections above preserve the actual human judgments and revisions. |
| High | Answer evidence | The previous answer planner deduplicated most questions by filing, leaving one excerpt for several single-filing questions. `prospectus_evaluation.py`, the notebook and `prepare_evaluation.py` now pass explicit single-filing scopes, keep multiple passages and reject foreign evidence on those scopes. Newly prepared answer case IDs change when evidence changes. Historic cases are retained. |
| High | Citation and cache validation | `prospectus_backend.py` rejects newly generated answers with unknown citation IDs before cache write and rejects cached evidence that resolves outside the request scope. `prospectus_evaluation.py` checks cached benchmark result identity and distinguishes unknown citations from known evidence IDs missing a returned mapping. `gradio_review.py` surfaces mapping or metadata discrepancies. |
| Medium | Answer rubric | Direct CSV imports could mark factual correctness or other required dimensions NA, causing the exporter to exclude those ratings. NA is now accepted only for the abstention dimension. |

q05 benchmark evidence includes the American Express card-receivables passage and auto-deal distractors. q14's frozen answer evidence contains the qualifying May AFS source at rank 6 despite the filing miss at five. q18's cited contractual sales, pledge and recharacterization evidence can support intended transfer structure, but does not prove a legally effective true sale at each step. The historical demo's opening “No” is too categorical. q19 retrieves background student-loan references from a trustee litigation disclosure and a description of sponsor activity. They do not establish collateral in the indexed deals. All four benchmark answers are pending. Citation checks validate references and provenance. Human review is required to verify individual claims.

Research Assistant custom responses are stored under `data/processed/task2_answers/custom_*.json` and reuse the exact question, scope and checkpoint key. Benchmark completions are stored separately under `data/processed/evaluation_runs/answers/` by planned evidence identity. Run the notebook’s offline Task 2 planning and export cells before authorizing benchmark completions so the current single-filing evidence rule is reflected. Use the answer review queue for the generated records. Held-out plans and scores are stored below their approved-manifest directory and eligible only after independent approval. The existing q18 retrieval supplement was developed with development evidence and cannot establish independent generalization.

### Remaining submission gates

1. Replace the exposed full-directory archive. If shared, rotate the credentials and retire the shared copy.
2. Adjudicate the six q14/s06 passage labels and settle whether q01 needs documentation of current physical holdings. Keep the q01 filing set incomplete until supported.
3. Approve the 15 held-out proposals through an independent reviewer, then run the isolated benchmark without changing the frozen set.
4. Obtain approval before any live generation or new embeddings. Complete the six answer rubric dimensions on generated responses. Keep the saved demos separate from benchmark results.
5. Confirm with the advisor whether the 424H HTML material satisfies the requested 424B/PDF deliverable and whether ticker or deal-type metadata is required. The indexed scope remains 12 of 122 filings.

Validation used `MPLCONFIGDIR=/tmp/pimco-mpl python3.12 -m unittest discover -s tests -v` on macOS and a byte-for-byte temporary re-export. Live API, external downloads, a new FAISS build, fresh Chrome, and Windows runtime tests were outside this audit run.
