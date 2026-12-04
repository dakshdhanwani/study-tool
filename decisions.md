# Architecture Decision Records

Key design decisions for TrueCite (Course Companion), with rationale and trade-offs.

---

## 1. Refusal over hallucination

**Decision:** When retrieved context is insufficient, the LLM outputs `NOT_IN_MATERIALS` and the app shows an explicit refusal card rather than a speculative answer.

**Rationale:** Study tool users need to trust citations. A confident wrong answer is worse than an honest "I don't know" — it can embed incorrect information at exam time.

**Trade-off:** Some questions that the model could partially answer from general knowledge are refused. Acceptable: the tool's value proposition is *your materials*, not general LLM knowledge.

---

## 2. Inline citations, not footnotes

**Decision:** Every claim is cited `[filename:page]` immediately in the answer text, not as a trailing reference list.

**Rationale:** Inline citations let the reader trace each individual sentence to its source without hunting through a footer. This is especially important for dense academic material where multiple sources may appear in a single paragraph.

**Trade-off:** Answers are slightly more verbose and require a citation parser to extract refs cleanly.

---

## 3. Hybrid search: BM25 + semantic with Reciprocal Rank Fusion

**Decision:** Every query runs both a semantic (pgvector cosine) and a keyword (BM25) search; results are merged via RRF before reranking.

**Rationale:**
- Semantic search handles paraphrasing and conceptual questions well but can miss exact terms (formula names, algorithm identifiers, proper nouns).
- BM25 catches exact matches that embeddings can dilute.
- RRF is parameter-light and robust to score scale differences between the two rankers.

**Trade-off:** Two retrieval passes per query; BM25 index is rebuilt in-session from Supabase chunk texts on first use, adding cold-start latency.

---

## 4. Cross-encoder reranking after fusion

**Decision:** After RRF fusion, the top ~20 candidates are reranked by `ms-marco-MiniLM-L-6-v2` and the top 6 are passed to the LLM.

**Rationale:** Bi-encoder embeddings (used in vector search) trade accuracy for speed. A cross-encoder attends to query–chunk interaction directly and produces much better relevance scores, at the cost of being too slow to run over the full corpus.

**Trade-off:** An extra local model load (~22 MB). Reranking over 20 candidates is fast enough to be imperceptible.

---

## 5. Gemini Vision for OCR

**Decision:** Handwritten image scans are processed by Gemini Vision rather than a traditional OCR library (Tesseract, EasyOCR).

**Rationale:**
- Gemini is already a project dependency; no additional install or binary.
- Gemini Vision handles cursive, mixed print/cursive, diagrams with labels, and low-contrast images significantly better than rule-based OCR.
- Removes a heavyweight system dependency from the requirements.

**Trade-off:** OCR costs Gemini API tokens. Rate-limited on the free tier for large batches of images.

---

## 6. Supabase for all persistence

**Decision:** pgvector (vector search), PostgreSQL (conversation memory, document registry), and Supabase Storage (raw files) are all hosted on a single Supabase project.

**Rationale:**
- Zero local state: the app can be restarted or redeployed without losing data.
- pgvector eliminates a separate vector database (Pinecone, Weaviate, Qdrant).
- One platform, one connection string, one dashboard for debugging.
- Free tier covers typical single-user study workloads.

**Trade-off:** Vendor lock-in to Supabase's API surface. Cold queries on the free tier can have noticeable latency due to database pausing.

---

## 7. Local mode fallback (SQLite + ChromaDB)

**Decision:** When `SUPABASE_URL` is absent, the app automatically switches to SQLite for relational data and ChromaDB for vectors, all on local disk.

**Rationale:** Lowers the barrier to a first run — a student can test the tool with just a Gemini API key. Avoids a hard dependency on a third-party service for evaluation and development.

**Trade-off:** Two storage backends to maintain in parallel. Local mode data doesn't persist across machines.

---

## 8. `all-MiniLM-L6-v2` for embeddings

**Decision:** Sentence-transformers `all-MiniLM-L6-v2` (384-dim) is used to embed chunks and queries.

**Rationale:**
- Runs entirely locally — no embedding API calls, no cost, no latency spike.
- 384 dimensions keeps the pgvector index small and queries fast.
- Well-benchmarked on retrieval tasks; good enough for dense academic text.

**Trade-off:** Smaller than OpenAI `text-embedding-3-large` or Gemini embeddings. For highly technical domains (math-heavy PDFs), larger models would improve recall.

---

## 9. Query expansion for coreference resolution

**Decision:** Follow-up queries like "explain it further" or "what does that algorithm do?" are rewritten into self-contained queries by resolving pronouns and demonstratives against conversation history before hitting the retrieval pipeline.

**Rationale:** A coreference-unresolved query produces poor retrieval results because the vector index has no concept of "it" — the embedding is near-zero signal. Rewriting the query before search dramatically improves multi-turn retrieval quality.

**Trade-off:** An extra LLM call per follow-up question. Mitigated by using a fast/cheap model tier for expansion.

---

## 10. User-scoped data isolation

**Decision:** Every Supabase query filters by `user_id` UUID. No row-level security policy is enforced at the database level in the current schema.

**Rationale:** Simplifies development; the application layer enforces isolation. The service role key means the app has full table access anyway.

**Trade-off:** A bug in the application layer could expose another user's data. For a production multi-tenant deployment, row-level security (RLS) policies should be added to every table so the database enforces isolation independently of application code.

---

## 11. Streamlit for the frontend

**Decision:** UI is built entirely in Streamlit rather than a React/Next.js frontend.

**Rationale:**
- Streamlit lets the Python backend serve the UI without a separate build step or API layer.
- Rapid iteration on RAG pipeline and UI simultaneously.
- Acceptable for a study tool where the primary audience is a single user or small cohort.

**Trade-off:** Streamlit's execution model (full re-run on every interaction) limits real-time streaming and fine-grained interactivity. A production version would likely separate the backend into a FastAPI service with a proper frontend.
