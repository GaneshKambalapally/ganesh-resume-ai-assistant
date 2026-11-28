# Stage 2 RAG evaluation (2026-11-28)

Golden dataset: 32 answerable + 6 refusal questions (`backend/app/eval/golden_dataset.json`). Chunks: 300 chars, 100 overlap. Embeddings: `BAAI/bge-small-en-v1.5`. Retrieval: hybrid, top-k 4.

## Retrieval metrics (no LLM needed)
| Metric | Value |
|---|---|
| Context precision@4 (retrieved chunks that overlap a reference passage) | 0.352 |
| Context recall (reference passages covered by the retrieved chunks) | 0.922 |
| Hit rate @4 (right source document in top-k) | 1.0 |
| MRR | 0.948 |

## End-to-end RAGAS metrics
Not run yet: needs `GROQ_API_KEY` and `GROQ_MODEL` in `backend/.env` (faithfulness, answer correctness, answer relevancy and LLM-based context precision/recall use an LLM judge).

## Per-question retrieval results
| id | question | source hit | precision | recall |
|---|---|---|---|---|
| q01 | What is Ganesh's notice period? | True | 0.5 | 1.0 |
| q02 | Where is Ganesh based? | True | 0.0 | 0.0 |
| q03 | Is Ganesh open to relocating or working abroad? | True | 0.5 | 1.0 |
| q04 | Which work modes does Ganesh accept? | True | 0.25 | 1.0 |
| q05 | Is Ganesh looking for contract or full-time roles? | True | 0.5 | 1.0 |
| q06 | What are Ganesh's salary expectations? | True | 0.25 | 1.0 |
| q07 | What role is Ganesh targeting? | True | 0.5 | 1.0 |
| q08 | How many years of experience does Ganesh have? | True | 0.5 | 1.0 |
| q09 | Where does Ganesh currently work? | True | 0.25 | 1.0 |
| q10 | What is Ganesh's engineering degree and from where? | True | 0.25 | 1.0 |
| q11 | Where did Ganesh do his intermediate? | True | 0.25 | 1.0 |
| q12 | Which school did Ganesh attend for 10th grade? | True | 0.25 | 1.0 |
| q13 | Which certifications does Ganesh hold? | True | 0.25 | 1.0 |
| q14 | When did Ganesh earn the Claude Certified Developer Foundations certification? | True | 0.75 | 1.0 |
| q15 | When did Ganesh pass the Claude Certified Associate Foundations exam? | True | 0.5 | 1.0 |
| q16 | What is the DHS Trusted Tester certification? | True | 0.25 | 1.0 |
| q17 | When did Ganesh pass the ISTQB exam? | True | 0.75 | 1.0 |
| q18 | What are the stages of Ganesh's AI-assisted test automation pipeline? | True | 0.5 | 1.0 |
| q19 | Which technologies did Ganesh use in the test automation project? | True | 0.5 | 1.0 |
| q20 | What is the status of Ganesh's web-based resume chatbot project? | True | 0.5 | 1.0 |
| q21 | What was Ganesh's role at Wipro? | True | 0.75 | 1.0 |
| q22 | What did Ganesh do earlier at TCS before becoming an Agentic AI Engineer? | True | 0.0 | 0.5 |
| q23 | What is the Trapeze project? | True | 0.0 | 1.0 |
| q24 | When is Ganesh available for interviews? | True | 0.25 | 1.0 |
| q25 | What interview formats does Ganesh offer? | True | 0.0 | 0.0 |
| q26 | How can a recruiter schedule an interview? | True | 0.25 | 1.0 |
| q27 | What are Ganesh's long-term career goals? | True | 0.25 | 1.0 |
| q28 | Which industries is Ganesh interested in? | True | 0.25 | 1.0 |
| q29 | What recognition has Ganesh received? | True | 0.5 | 1.0 |
| q30 | Which tools does Ganesh use for LLM evaluation and safety? | True | 0.25 | 1.0 |
| q31 | Which vector databases has Ganesh worked with? | True | 0.5 | 1.0 |
| q32 | What is Ganesh's GitHub profile? | True | 0.25 | 1.0 |
