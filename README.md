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

**Example:**

- Collected 122 SEC ABS prospectus filings (form 424H, 2024–2026) from 15 issuers, including Toyota, Ford, Honda, CarMax, American Express, Verizon and Wells Fargo.
- Extracted and cleaned the text with Python, pandas and BeautifulSoup, and built an index with deal name, filing date, filing type and SEC links (metadata matched for 122 of 122 filings).
- Split the filings into 42,283 chunks and built hybrid search: OpenAI text-embedding-3-small vectors in a FAISS index, combined with TF-IDF keyword scores using Reciprocal Rank Fusion.
- Generated short answers with [S#] citations using an LLM with strict rules: use only the retrieved passages, cite every claim, and say when the evidence is missing.
- Built a Streamlit app with a Research Assistant, Prospectus Explorer, Evaluation dashboard and human Evaluation Review workspace.
- Wrote and verified a 20-question test set with expected issuers, and built a versioned evaluation benchmark with human review.


---

## 👩🏽‍💻 **Setup and Installation**

Requirements: Python 3.12 (recommended), and the team's data/processed/ folder (too large for GitHub; ask the team for a copy).

# 1. Get the code
git clone https://github.com/Break-Through-Tech/PIMCO-1C-ai-surveillance-analysis-based-on-abs-prospectuses.git
cd PIMCO-1C-ai-surveillance-analysis-based-on-abs-prospectuses

# 2. Install dependencies
python -m pip install -r requirements.txt        # Windows: py -3.12 -m pip install -r requirements.txt

# 3. Run the app
streamlit run app.py                              # Windows: py -3.12 -m streamlit run app.py

Open the localhost URL shown in the terminal.

Data files. Restore the team's matching data/processed/ folder before launching. The app needs:
- abs_chunks.jsonl.gz, abs_openai_semantic.faiss and abs_openai_semantic_state.json (chunks and search index)
- task2_answers/ and toyota_true_sale_rag_answer.json (saved answers for offline demos)
- evaluation_runs/task2_v1/ (evaluation results)

Using the app. The app opens in Research Assistant. Choose a document scope, then load a saved example (Toyota collections, Toyota custody, or cross-filing electronic custody) from Saved examples. Click View evidence on any answer to see its sources. Saved examples work without an API key.

Live questions (optional). Put API_KEY (or OPENAI_API_KEY) and, if required, OPENAI_BASE_URL in a .env file in the project root. .env is git-ignored, so never commit keys. Tick Allow live API calls for this submission before sending a new question. Each new question uses one embedding request and one completion, with a limit of three per browser session.

Notebook. notebooks/btt_ai_fall_studio_pimco_1c.ipynb contains the full pipeline (data collection through evaluation) and shares its retrieval and answer code with the app (prospectus_backend.py).

Tests. python -m unittest discover -s tests -v

Windows notes.

Use Python 3.12. We hit errors with Python 3.14.
prospectus_evaluation.py uses fcntl, which is Mac/Linux only. On Windows, wrap the import in try/except ImportError and skip the fcntl.flock call when it is unavailable.
When unzipping from GitHub, Windows may create a nested folder with the same name. Run commands from the folder that contains app.py.

---

## 🏗️ **Project Overview**

- This project is part of the Break Through Tech AI Program, developed with PIMCO as the AI Studio host company.
- ABS prospectuses average about 147,000 words each (83,000 to 586,000). Answering one question across many deals by hand takes hours.
- Goal: let a user ask a question in plain English, such as "Which deals appear to use paper (physical) custody?", and get back the relevant deals, a short answer, and the supporting passages with links to the SEC filing.
- Why it matters: analysts can screen many deals at once for features like custody, servicing and borrower credit quality, and every answer can be checked against its source.

---

## 📊 **Data Exploration**

- 122 HTM prospectus filings (SEC form 424H), filing dates 2024–2026, collected from SEC EDGAR.
- 15 issuers across auto loans and leases, motorcycle loans, credit cards (American Express), phone device payment plans (Verizon) and commercial mortgages (Wells Fargo).
- Text extracted with BeautifulSoup; 0 empty documents, 0 missing dates, names, CIKs or SEC URLs.
- SEC metadata matched by filename to 122 of 122 filings. Five filenames map to multiple manifest accessions; the notebook resolves these from local HTML and SEC filing evidence.
- Keyword search baseline:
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

Search method comparison (pilot questions):

| Method            | Result                   |                                                              
|------------------|---------------|
| Keyword / regex   | Broad terms matched all 122 filings; "physical custody" matched 0 | 
| Semantic only       | 	Precision@5 = 0.20 on the "true sale" question   |
| Hybrid (final)        | Precision@5 = 0.40 on the "true sale" question; 0.80 on a cross-deal custody question  |

**Answer quality (manual review of 5 answers):** 5 of 5 had valid citation IDs; 4 of 5 passed on factual correctness, citation support and handling uncertainty. The fifth (true sale) was correct but opened with a "No" that was too definitive, which led to the stricter task2_v2 prompt. When asked for a custodian's street address that the filings don't contain, the model correctly declined to invent one.

**20-question benchmark:** 8 of 20 questions could be tested within the 12 indexed filings. For every cross-deal question we could test, at least one expected issuer appeared in the top 5 results. The other 11 questions need issuers that are not yet embedded (e.g. Harley-Davidson, BMW, Verizon, Wells Fargo), and the trick question (student loans) is scored by human review.

**Key findings:**
- Combining meaning-based and keyword search worked better than either alone.
- Strict, citation-first prompting kept answers grounded and honest about missing evidence.
- Near-identical filings from one issuer can crowd the top results, so results should be grouped by issuer.
- Table-of-contents text can outrank substantive passages and should be down-weighted.


---

## 🚀 **Next Steps**

- Embed the remaining 110 filings (budget permitting) and re-run the full 20-question benchmark.
- Complete the human review of the top-5 passages and generated answers to report final Precision@5, recall and answer-quality scores.
- Recommendations for PIMCO: use hybrid search for long legal and financial documents, and always show sources with a human reviewer in the loop.
- With more time: add final 424B prospectuses and more deal types, re-rank results by section, and try a multi-step agent that compares deals and writes summaries.
- Known limitations: partial document coverage; evaluation questions were written by the team rather than an independent held-out set; the app was built and tested mainly on macOS.

---

## 📝 **License**

Specify how your project can be used by others. Choose an appropriate license and link it here (e.g., MIT, Apache 2.0). Make sure your Challenge Advisor approves of the selected license type. 

**Example:**
This project is licensed under the MIT License.

---

## 📄 **References**

- SEC EDGAR Full-Text Search: https://www.sec.gov/edgar/search/
- OpenAI embeddings (text-embedding-3-small)
- FAISS: https://github.com/facebookresearch/faiss
- Streamlit: https://streamlit.io
- Cormack, Clarke & Büttcher (2009), Reciprocal Rank Fusion outperforms Condorcet and individual rank learning methods

---

## 🙏 **Acknowledgements** 

Thank you to our Challenge Advisor Ji Zhang and the PIMCO team, our AI Studio Coach Darshan Ugale, and the Break Through Tech AI Program for their guidance and support.
