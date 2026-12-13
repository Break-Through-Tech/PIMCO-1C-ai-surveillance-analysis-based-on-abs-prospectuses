# ABS Prospectus Research Assistant · PIMCO × Break Through Tech AI Studio

An AI research assistant built with **PIMCO** that answers plain-English questions about SEC asset-backed securities (ABS) prospectuses, finds the relevant deals, and cites the exact passages behind every answer.

---

### 👥 **Team Members**

| Name | GitHub Handle | Contribution |
|---|---|---|
| Saivya Telang | [@saivyatelang](https://github.com/saivyatelang) | Data collection and text extraction, metadata organization, 20-question test set, human evaluation of 75 retrieved passages, README |
| Mahi Sheth | [@Mahisheth](https://github.com/Mahisheth) | Chunking and embeddings, LLM answers with citations, Gradio app (and earlier Streamlit app), evaluation pipeline |
| Maxi Tran | [@ktranvu](https://github.com/ktranvu) | Semantic retrieval, hybrid search, search method comparison |

---

## 🎯 **Project Highlights**

- Built a **retrieval-augmented generation (RAG) assistant** that answers analyst questions across **122 SEC ABS prospectuses** (~18 million words) and cites the exact source passage for every claim.
- Showed that **keyword search alone fails** on legal text ("custodian" appears in all 122 filings; "physical custody" in none) and that **hybrid search** (meaning + keywords) **doubled precision** over meaning-only search on a pilot question (0.20 → 0.40).
- In a **human review of 75 retrieved passages**, at least one directly relevant passage appeared in the top 5 for **14 of 15** questions, and **85%** of top-5 results were at least partially relevant.
- Delivered a **local Gradio app** (Research Assistant, Prospectus Explorer, Evaluation, Evaluation Review) that works offline with saved examples and refuses to guess when the filings don't contain the answer.

---

## 👩🏽‍💻 **Setup and Installation**

### Repository structure

```
├── gradio_app.py              # Main app (Gradio): research assistant, explorer, evaluation
├── gradio_review.py           # Gradio evaluation dashboard and human review workspace
├── prospectus_backend.py      # Core pipeline: hybrid search + cited answer generation
├── prospectus_evaluation.py   # Benchmark replay, metrics, citation checks, exports
├── prospectus_review.py       # Saving and exporting human review judgments
├── prospectus_task2.py        # Scoped 16-question benchmark
├── prospectus_provenance.py   # Resolves SEC manifest/accession collisions
├── prepare_evaluation.py      # CLI: restore ratings, check caches, plan evaluation batches
├── app.py, evaluation_review_page.py   # Legacy Streamlit app (kept as a fallback)
├── notebooks/                 # End-to-end notebook: collection → retrieval → evaluation
├── data/                      # raw/ (122 SEC HTML filings), manifest.csv; processed/ is shared separately
├── eval/                      # Test questions, AI and human review files, evaluation results
├── docs/                      # Evaluation guide, readiness report, figures, app screenshots
├── tests/                     # Unit and integration tests
└── requirements.txt
```

### Run the app

1. **Clone the repository**
   ```bash
   git clone https://github.com/Break-Through-Tech/PIMCO-1C-ai-surveillance-analysis-based-on-abs-prospectuses.git
   cd PIMCO-1C-ai-surveillance-analysis-based-on-abs-prospectuses
   ```
2. **Create a Python 3.12 environment and install dependencies**
   ```bash
   python -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   python -m pip install -r requirements.txt
   ```
3. **Add the processed data.** The search index is too large for GitHub. Ask the team for `pimco-processed-data.zip` and extract it in the repository root so that `data/processed/abs_chunks.jsonl.gz`, `abs_openai_semantic.faiss` and `abs_openai_semantic_state.json` exist.
   ```bash
   python -m zipfile -e pimco-processed-data.zip .
   ```
4. **Start the app** and open `http://127.0.0.1:7860`.
   ```bash
   python gradio_app.py
   ```
   In **Research Assistant**, choose **Saved examples → Load example** to see cited answers. No API key is needed for saved examples.
5. **Optional: live questions.** Put `API_KEY` (or `OPENAI_API_KEY`) and, if needed, `OPENAI_BASE_URL` in a `.env` file (git-ignored), then run `python gradio_app.py --enable-live-api`. Live use is capped at three new questions per session.
6. **Run the tests**
   ```bash
   python -m unittest discover -s tests -v
   ```

Detailed instructions for the demo, live API use and the evaluation workflow are in the **[Evaluation Guide](docs/EVALUATION_GUIDE.md)**.

---

## 🏗️ **Project Overview**

**Objective.** Let a user ask a plain-English question, such as *"Which deals appear to use paper (physical) custody?"*, and get back the relevant deals, a short answer, and the supporting passages with links to the SEC filing.

**Business relevance.** ABS diligence and surveillance means comparing specific structural terms (custody of receivable files, true sale, collections, servicing, borrower credit quality) across many deals. Each prospectus averages about **147,000 words**, so finding one term across a library of deals by hand is slow. A cited assistant speeds up the first pass, keeps an analyst in the loop, and leaves an **audit trail** back to the exact SEC passage.

**Scope.** 122 SEC 424H prospectuses from 15 issuers (2024–2026). Within the project's API budget, **12 filings are fully indexed** for semantic search; the Prospectus Explorer covers all 122.

**Approach (staged, one milestone per month).**
1. **Data collection and keyword search** (September)
2. **Semantic retrieval and cited LLM answers** (October)
3. **User interface and evaluation** (November–December)

---

## 📊 **Data Exploration**

**Source and size.** 122 HTML prospectus filings (SEC form 424H, 2024–2026) downloaded from [SEC EDGAR](https://www.sec.gov/edgar/search/), plus a manifest of SEC metadata (`data/manifest.csv`). The filings average about 147,000 words (range 83,000–586,000), roughly 18 million words in total.

**Structure.** Each filing becomes one row in an index table with: deal/entity name, filing date, filing type, file name, CIK, accession number, primary document name, SEC document URL, and the extracted text.

![Filings per issuer](docs/figures/filings_per_issuer.png)
*Figure 1. The corpus covers 15 issuers across auto loans (prime and subprime), auto leases (BMW), motorcycle loans (Harley-Davidson), credit cards (American Express), device payment plans (Verizon) and commercial mortgages (Wells Fargo). Auto lenders dominate, with up to 11 filings per issuer.*

**Preprocessing and cleaning.**
- Removed HTML formatting with BeautifulSoup and normalized whitespace. Result: 0 empty documents, and no missing dates, names, CIKs or SEC URLs.
- Matched SEC metadata to **122 of 122** filings. Five filenames map to multiple manifest entries; `prospectus_provenance.py` resolves them using evidence from the filing text.
- Split each filing into **500-word chunks with a 75-word overlap** (42,283 chunks), each carrying its deal name, filing date and SEC link.
- **Assumptions:** 424H (preliminary) filings are representative of deal structure; two Bridgecrest records that share one accession number are kept as separate entity records.

**Insight from exploration.** Simple keyword search can't separate the deals:

![Keyword baseline](docs/figures/keyword_baseline.png)
*Figure 2. Broad terms such as "custodian" appear in every filing, while the exact phrase "physical custody" appears in none, because issuers describe the same arrangement in different words. Many top keyword hits were table-of-contents lines rather than substantive text. This motivated meaning-based search.*

---

## 🧠 **Model Development**

No model was trained. The system combines pretrained models with retrieval, which suits a small, text-heavy corpus where answers must be traceable to their source.

```mermaid
flowchart LR
    A[Question in plain English] --> B[Semantic search<br/>OpenAI embeddings + FAISS]
    A --> C[Keyword search<br/>TF-IDF]
    B --> D[Reciprocal Rank Fusion<br/>merge both rankings]
    C --> D
    D --> E[Top 8 passages<br/>with deal + SEC link]
    E --> F[LLM answer<br/>strict citation rules]
    F --> G[Citation check<br/>every S# must exist]
```

| Step | What we did | Why we chose it |
|---|---|---|
| Chunking | 500-word chunks, 75-word overlap → 42,283 chunks | Small enough to embed and cite precisely; the overlap keeps sentences that cross a boundary |
| Embeddings | OpenAI `text-embedding-3-small` (1,536 dimensions) in a FAISS index; checkpointed and resumable | Matches meaning, not just exact words; checkpoints avoid paying twice |
| Keyword scores | TF-IDF over the indexed chunks | Catches exact legal terms (e.g. "true sale") that embeddings can miss |
| Hybrid retrieval | Semantic and keyword rankings merged with Reciprocal Rank Fusion | More robust than either method alone, with no tuning of score weights |
| Answer generation | Top 8 passages sent to the LLM with a strict prompt: answer only from the excerpts, cite every claim as `[S#]`, say "not established" instead of guessing, and don't confuse a sale with a pledge or lien recording with custody | Grounded, checkable answers suited to financial due diligence |
| Citation checks | Every `[S#]` is checked against the passages actually supplied | Catches invented or broken citations |
| Evaluation | 20-question test set with expected issuers; human ratings (0/1/2) of top-5 passages; AI judge for comparison | Measures retrieval quality the way an analyst would judge it |

### Code highlights

| File | Key functions / classes | What it does |
|---|---|---|
| `prospectus_backend.py` | `hybrid_search`, `generate_answer_from_passages`, `answer_new_question`, `ProspectusBackend` | Core pipeline shared by the app and notebook: retrieves passages two ways, merges the rankings, generates a cited answer and caches it |
| `gradio_app.py` | `build_app`, `evidence_html`, `explorer_table` | Builds the Gradio interface: research chat with evidence cards, filing explorer with SEC links, saved offline examples |
| `gradio_review.py` | `ReviewWorkspace`, `dashboard` | Evaluation dashboard and human review screens (rate passages, verify filings, review answers) |
| `prospectus_evaluation.py` | `benchmark_replay`, `citation_checks`, `summarize_retrieval`, `export_benchmark` | Replays saved retrievals, checks citations, computes metrics, writes versioned exports |
| `prospectus_review.py` | `save`, `export_review`, `restore_passage_reviews` | Saves human judgments with revision history and recalculates metrics |
| `prospectus_task2.py` | `replay`, `score`, `export` | Runs the scoped 16-question benchmark |
| `prepare_evaluation.py` | `main` (CLI) | Restores shared ratings, checks caches and lists pending evaluation batches |
| `notebooks/btt_ai_fall_studio_pimco_1c.ipynb` | — | Full workflow: collection, cleaning, keyword search, chunking, embeddings, retrieval and evaluation |

---

## 📈 **Results & Key Findings**

**Baseline vs. final system (pilot questions).**

| Method | Result |
|---|---|
| Keyword / regex (baseline) | Broad terms matched all 122 filings; "physical custody" matched 0 |
| Semantic only | Precision@5 = 0.20 on the "true sale" question |
| **Hybrid (final)** | **Precision@5 = 0.40** on the "true sale" question; 0.80 on a cross-deal custody question |

![Hybrid vs semantic](docs/figures/hybrid_vs_semantic.png)
*Figure 3. Adding keyword scores to semantic search doubled the share of relevant passages in the top 5 on the pilot "true sale" question.*

**Human-reviewed retrieval (75 passages).** We rated the top 5 passages for 15 development questions (within the 12 indexed filings) as 2 = directly relevant, 1 = partially relevant, 0 = off topic.

| Metric | Result |
|---|---|
| Hit@5 (at least one directly relevant passage in the top 5) | **93.3%** (14 of 15) |
| Top-ranked passage directly relevant | **80%** (12 of 15) |
| Precision@5, strict (score 2 only) | **46.7%** (35 of 75) |
| Precision@5, lenient (score 1 or 2) | **85.3%** (64 of 75) |
| Filing Hit@5 (6 verified filing sets) | **83.3%** (5 of 6) |

![Human relevance ratings](docs/figures/human_relevance_ratings.png)
*Figure 4. Only 11 of the 75 top-5 passages were off topic, so even imperfect results usually pointed the analyst to the right part of the filing.*

**Answer quality.** In a manual review of 5 saved answers, all 5 had valid citations and 4 of 5 passed on factual correctness, citation support and handling uncertainty. Asked for a custodian's street address that the filings don't contain, the model declined to invent one.

**AI judge vs. human review.** An AI reviewer rated the same passages. Its overall precision was close to ours (44% vs. 48% in an early comparison), but it gave the exact same score only about **56%** of the time, so AI ratings are useful for screening but not as a replacement for human review.

More detail (per-method breakdowns, export IDs, audit) is in the [readiness report](docs/READINESS.md).

---

## 💬 **Discussion and Reflection**

**What worked**
- **Hybrid search.** Meaning-based search handled varied wording; keyword scores recovered exact legal terms. Together they outperformed either alone.
- **Citation-first prompting.** Restricting the model to supplied passages and requiring `[S#]` citations kept answers checkable and made it say "not established" when evidence was missing.
- **Human evaluation.** Rating passages by hand exposed problems that automated scores missed.

**What didn't, and why**
- **Crowding.** Issuers file near-identical prospectuses every quarter, so one issuer could fill the whole top 5. We now measure results across companies.
- **Broad questions.** "Which deals hold paper contracts?" applies to almost every auto deal, so precision was low; specific questions perform much better.
- **Overconfident wording.** An early answer opened with a flat "No" where the evidence only supported "not established", which led to a stricter prompt.
- **Coverage.** The API budget limited embeddings to 12 of 122 filings, so 11 of the 20 test questions could not be fully tested.
- **Platform issues.** The app first failed on Windows (a Mac-only file-locking call, Python 3.14 incompatibilities, memory errors during export). These were fixed and the setup was documented.

---

## 🚀 **Next Steps**

- **Scale coverage:** embed the remaining 110 filings and re-run all 20 test questions.
- **Independent evaluation:** score a held-out question set written by PIMCO analysts, and review generated answers claim by claim.
- **Better ranking:** group results by issuer, down-weight table-of-contents text, and re-rank by prospectus section.
- **Broader data:** add final 424B prospectuses and more ABS sectors.
- **Stretch goal:** a multi-step agent that compares deals side by side and writes summaries.
- **Recommendations for PIMCO:** use hybrid search for long legal and financial documents, always show sources, and keep an analyst in the loop.

---

## 📝 **License**

This repository was created for educational purposes as part of the Break Through Tech AI Studio program in collaboration with PIMCO. It is **not released under an open-source license**; all rights are reserved. SEC filings are public documents from [SEC EDGAR](https://www.sec.gov/edgar/search/).

---

## 📄 **References**

- SEC EDGAR Full-Text Search: https://www.sec.gov/edgar/search/
- OpenAI embeddings (`text-embedding-3-small`): https://platform.openai.com/docs/guides/embeddings
- FAISS: https://github.com/facebookresearch/faiss
- Gradio: https://www.gradio.app
- Cormack, Clarke & Büttcher (2009), *Reciprocal Rank Fusion outperforms Condorcet and individual rank learning methods*

---

## 🙏 **Acknowledgements**

Thank you to our Challenge Advisor **Ji Zhang** and the PIMCO team, our AI Studio Coach **Darshan Ugale**, and the **Break Through Tech AI Program** for their guidance and support.
