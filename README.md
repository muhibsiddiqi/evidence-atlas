# Evidence Atlas

**Document intelligence with verifiable citations.**

Evidence Atlas is a local retrieval augmented question answering workspace for operational handbooks and policy documents. Instead of trusting an unrestricted model response it exposes the exact passages behind every answer. The default engine is extractive and runs without a GPU or external credentials. An optional local Ollama model can turn selected evidence into a synthesized response.

## Browser demo

**[Open the live demo](https://muhibsiddiqi.github.io/evidence-atlas/)**

The browser preview in `docs/` runs hybrid retrieval and source citation directly in the browser. You can index text or Markdown and ask questions without a server. PDF parsing and optional local language model synthesis require the Python application. Document content is stored in browser storage.

Preview locally with `python -m http.server 8080 --directory docs` and open http://localhost:8080. The browser implementation can be tested with `node docs/engine.test.mjs`.

## What makes it different

* Text and PDF ingestion with page references and duplicate detection
* Hybrid BM25 and character ngram TF IDF retrieval joined through reciprocal rank fusion
* Passage diversity across documents and a conservative evidence threshold
* Citation grounded extractive answers with abstention for insufficient evidence
* Optional local generation restricted to evidence with citation validation and extractive fallback
* SQLite persistence and a browser workspace with ranked retrieval diagnostics
* Reproducible retrieval and answer evaluation against a bundled synthetic policy handbook

## Run locally

Python 3.12 is recommended.

```bash
python -m venv .venv
# Activate the environment for your operating system
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000
```

Open http://127.0.0.1:8000 and choose **Load demo handbook**. Try a question such as "How long are operational audit logs retained?" or upload your own text document or text based PDF.

The database defaults to `atlas.sqlite`. Set `ATLAS_DB` to use another local path. API documentation is available at http://127.0.0.1:8000/docs.

### Optional local language model

Run a compatible Ollama model on your machine and set `ATLAS_OLLAMA_MODEL` to its exact installed model name before starting the API. The application connects to the local Ollama server at port 11434. Model calls are optional. If a call fails or returns invalid citation references the extractive answer remains available. The browser always shows the original evidence.

## Architecture

```mermaid
flowchart LR
  A[Text or PDF] --> B[Chunk and index]
  B --> C[(SQLite)]
  Q[Question] --> D[BM25 retrieval]
  Q --> E[Character TF IDF]
  C --> D
  C --> E
  D --> F[Reciprocal rank fusion]
  E --> F
  F --> G[Evidence sentence selection]
  G --> H[Optional local synthesis]
  G --> I[Extractive fallback]
  H --> J[Answer and citations]
  I --> J
```

## Verification

```bash
python -m unittest discover -s tests -v
python -m app.evaluate
```

The evaluation reports recall at 3 and mean reciprocal rank with expected answer matching and abstention. The six small synthetic benchmark cases are smoke tests rather than evidence of general retrieval quality. Model synthesis is optional and has not been evaluated against a real local model.

## Design notes

The application has no authentication and is intended for local use. Do not expose it to a shared network without authentication, access controls and file processing isolation. Scanned PDFs need OCR before ingestion. The default retrieval index is rebuilt on each question and is appropriate for small document collections. Character similarity is lexical rather than a trained embedding model. Model citation validation does not guarantee factual entailment. Review evidence before using any answer in a consequential decision.
