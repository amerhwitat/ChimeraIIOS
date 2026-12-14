# Chimera global knowledge and RNN training

The canonical retrieval corpus is `data/neural/knowledge_database.json`. It starts with source-grounded, concise summaries across computing, economics, agriculture, space, physics, chemistry, programming languages, Unicode/multilingual data, history and evidence quality.

## Refresh workflow

- `knowledge/research_sources.json` defines allow-listed source roots and hard crawl limits.
- `tools/knowledge/recursive_harvester.py --run` follows same-host HTTPS links to depth 2, checks robots.txt, applies per-host delays and byte/page limits, and stores only short excerpts with provenance in quarantine.
- Crawler records are marked `review_status: quarantine`; they are not eligible for training until reviewed and promoted.
- `tools/knowledge/train_knowledge_rnn.py` trains only reviewed records and writes a validated RNN checkpoint.
- `.github/workflows/knowledge-harvest-train.yml` supports manual runs and a weekly refresh. It commits only the database and model checkpoint when they change.

## Model scope

The checked-in checkpoint is a small character-level vanilla RNN, not a foundation LLM. It is useful for controlled language-model experiments and advisory scoring; it does not provide semantic retrieval, factual reasoning or general-purpose assistant capability. Retrieval knowledge and model weights are separate artifacts.

## Rights and safety

Only public HTTPS source roots are configured. Respect source terms, robots directives and API limits. Copyrighted standards and restricted datasets must remain metadata-only unless reuse is explicitly permitted. Downloaded material is data, never executable code or model instructions. No remote code execution, privileged action, or automatic promotion of crawler excerpts is allowed.
