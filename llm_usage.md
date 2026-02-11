# LLM Usage Documentation

## Overview
This project uses Large Language Models (LLMs) as reasoning assistants within a controlled and validated workflow. LLMs do not make final decisions but support legal analysis under strict constraints.

---

## Where LLMs Were Used

### 1. Trademark Parsing (`parse_trademark.py`)
- Used to extract structured information from unstructured trademark text.
- Output validated through manual inspection.

### 2. Issue Detection (`detect_issues.py`)
- LLM analyzes trademark data against retrieved TMEP sections.
- Restricted to Retrieval-Augmented Generation (RAG).
- No external knowledge allowed.

---

## Where LLMs Were NOT Used
- Risk scoring
- Risk categorization
- Citation validation
- Final report formatting

These steps are implemented using deterministic, rule-based logic.

---

## Hallucination Prevention Measures
- LLM input limited to retrieved TMEP text only
- Citations verified against stored TMEP chunks
- Invalid citations discarded automatically

---

## Validation Process
- Generated issues manually cross-checked with official TMEP documentation
- Multiple prompt runs compared for consistency
- Final outputs reviewed before report generation

---

## Ethical & Legal Considerations
- System provides preliminary risk assessment only
- Designed to assist, not replace, trademark attorneys
- Human review recommended for HIGH and MEDIUM-HIGH risk cases
