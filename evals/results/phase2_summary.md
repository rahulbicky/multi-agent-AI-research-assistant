# Phase 2 Evaluation Results (`mode=live`, `model=openai/gpt-oss-20b`)

## Experiment A: Standard LLM (No RAG) vs. LLM + FAISS RAG
| Metric | Standard (No RAG) | With FAISS RAG |
| :--- | :---: | :---: |
| Avg Fact Recall | 0.125 | 0.75 |
| Avg Token F1 | 0.3403 | 0.5303 |
| Avg Retrieval Relevance | 0.0 | 0.6428 |
| Avg Latency (s) | 0.8802 | 0.6574 |
| Total LLM Calls | 8 | 8 |
| Total Tokens | 4311 | 2365 |

## Experiment B: Without Verification vs. With Semantic Verification
| Metric | Without Verification | With Semantic Verification |
| :--- | :---: | :---: |
| Avg Fact Recall | 0.9167 | 0.9167 |
| Hallucination Removal Rate | 0.0 | 1.0 |
| Avg Claim Support Rate | 0.625 | 1.0 |
| Avg Unsupported Claim Rate | 0.375 | 0.0 |
| Avg Citation Precision | 0.7778 | 1.0 |
| Unsupported Numerical Claims | 6 | 0 |
| Avg Latency (s) | 5.3628 | 12.1421 |
| Total LLM Calls | 6 | 12 |