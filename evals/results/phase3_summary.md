# Phase 3 Evaluation Results (`mode=live`, `model=openai/gpt-oss-20b`)

## Experiment A: Standard LLM (No RAG) vs. LLM + FAISS RAG (8 items)
| Metric | Standard (No RAG) | With FAISS RAG |
| :--- | :---: | :---: |
| Avg Fact Recall | 0.125 | 0.75 |
| Avg Token F1 | 0.3317 | 0.5303 |
| Avg Retrieval Relevance | 0.0 | 0.6428 |
| Avg Latency (s) | 1.045 | 0.6702 |
| Total Tokens | 4628 | 2367 |

## Experiment B: Without Verification vs. With Semantic Verification (8 items)
| Metric | Without Verification | With Verification |
| :--- | :---: | :---: |
| Avg Fact Recall | 0.9375 | 0.875 |
| Hallucination Removal Rate | 0.0 | 0.9375 |
| Avg Claim Support Rate | 0.625 | 1.0 |
| Avg Unsupported Claim Rate | 0.375 | 0.0 |
| Avg Citation Precision | 0.7708 | 1.0 |
| Unsupported Numerical Claims | 7 | 0 |
| Avg Latency (s) | 5.7076 | 12.0458 |

## Experiment C: Single-Agent vs. Multi-Agent Collaborative Research (3 cross-domain items)
| Metric | Single-Agent | Multi-Agent Collaborative |
| :--- | :---: | :---: |
| Avg Doc Fact Recall | 0.1667 | 1.0 |
| Code Fulfillment Rate | 1.0 | 1.0 |
| Citation Presence Rate | 0.0 | 1.0 |
| Avg Latency (s) | 10.8133 | 53.1019 |
| Total LLM Calls | 3 | 9 |