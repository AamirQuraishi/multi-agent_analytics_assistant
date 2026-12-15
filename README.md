# Multi-Agent Analytics Assistant

[**Live Demo**](https://aq-csv-analytics.streamlit.app/) · Fictional sample data and preset questions.

Upload a CSV from any domain, ask an aggregate question, inspect the generated SQL and export the actual answer. The supplied eight rows are **fictional** applications, with one missing duration. Aamir Quraishi’s course project, extended with AI assistance.

![Sample analysis in Streamlit](docs/result.png)

## Public demo entry point

Use Python 3.12 and `streamlit run demo.py` for the fictional eight-row sample with five preset questions. This mode disables uploads, free-text prompts and Ollama. It uses the same CrewAI, MCP subprocess, DuckDB query and JSON receipt as the local app.

## Quick start

Use Python 3.12 from this directory. No keys required.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
python -m streamlit run app.py
```

Open http://127.0.0.1:8501. Select Run analysis, inspect the SQL, then change the question. Downloaded JSON includes the query, aggregate rows, normalized source digest, field statistics and tool events. Treat it as sensitive.

| Question | Expected AI / Data / Product |
|---|---|
| How many applications by track? | 3 / 3 / 2 |
| average days by track | 5 / 6.5 / 7 |

## What executes

[Architecture](docs/architecture.md) · Streamlit → CSV profile over stdio MCP → validated plan → hierarchical CrewAI delegation → specialist MCP tool → DuckDB → validated receipt. The manager uses an explicit deterministic policy through CrewAI BaseLLM. It delegates means to the scientist and counts, sums, minima and maxima to the analyst. No language model is required for this path. The final display ignores generated prose and fails without a specialist receipt. Tests exercise both routes with actual child processes. The legacy free-form chat is retained in legacy_chat.py for reference only. It has no verified data path. The advisory helpers and original tasks YAML are separate.

The optional cross-check sends the operation part of the question to a local [Ollama chat endpoint](https://docs.ollama.com/api/chat). Export OLLAMA_MODEL to the exact installed local tag before launch. The default is llama3.2:3b. Use only a local model without cloud routing. The model selects an operation through a JSON schema. The code preserves grouping and requires agreement with an independently parsed command. Unsupported or conflicting plans are refused. Inspect the displayed SQL. No remote fallback. Configuration examples are shell variables, with telemetry disabled in the primary code path.

## Limits

UTF-8, up to 1 MB (1,048,576 bytes), 10,000 rows, 30 fields, 512 characters per value and 50 groups. Use unique ASCII headers starting with a letter, then letters, digits or underscores, at most 40 characters. Headers are lowercased. Blank values become null, counts include all rows and means exclude nulls. Simple decimals only. Leading zeros in numeric IDs can be lost. No filters, joins, unconstrained SQL or code execution. Only fixed function names and validated quoted columns reach a fresh in-memory connection with external access disabled.

Use local, non-sensitive data. Uploads live in Streamlit session memory. The source checksum is for reproducibility, not anonymization. Local software, diagnostics and report downloads can retain information. This is a single-user demonstration. Future improvements include explicit ID schemas, filter support with bound parameters and a larger intent test set.

## Live model check

With [Ollama](https://ollama.com/) serving locally, run the following in the activated environment. The [small Qwen checkpoint](https://ollama.com/library/qwen2.5:0.5b) needs about 398 MB. No model is distributed here.

```sh
ollama pull qwen2.5:0.5b
export OLLAMA_MODEL=qwen2.5:0.5b
python verify_model.py
```

[Measured results](docs/model-check.json) on Ollama 0.40.22 and Qwen2.5 0.5B gave four correct grouped outputs and two refusals on six development examples. Both refusals involved averages. An initial unconstrained attempt dropped grouping on all three initial prompts. The new policy declines mismatches. These are regression checks, not an unseen natural-language benchmark. The default rules path covers both averages. The 23 automated tests include real CrewAI and MCP calls, a missing-model check and a deliberately incorrect operation. The legacy chat's default 3B model was not tested here.
