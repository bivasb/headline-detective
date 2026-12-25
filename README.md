![Headline Detective](assets/banner.svg)

# Headline Detective

[![Tests](https://github.com/bivasb/headline-detective/actions/workflows/ci.yml/badge.svg)](https://github.com/bivasb/headline-detective/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-166534.svg)](LICENSE)

**Which listed companies does this announcement affect?**

An educational, local-first fintech project that takes one financial headline, identifies explicit company mentions and possible indirect exposure, resolves ticker identities against a directory, and returns a structured, inspectable investigation.

Unlike a sentiment scanner, it separates what the headline actually says, what the model hypothesizes, and what a ticker directory can establish.

## How it works

![Architecture](assets/architecture.svg)

![Conditional workflow](assets/workflow.svg)

For example, the invented headline **“Nvidia announces a new AI accelerator for cloud data centers”** yields these illustrative results:

| Candidate | Relevance | Resolution | Interpretation |
| --- | --- | --- | --- |
| Nvidia | Direct | NVDA | Named in the headline |
| AMD | Indirect | AMD | Possible competition, not established by the headline |
| TSMC | Indirect | TSM | Possible supply-chain exposure, not a confirmed supplier agreement |

An investigation of Alphabet can surface multiple share classes rather than silently choosing GOOG or GOOGL. An OpenAI mention can remain unresolved. A generic macro headline can yield no company candidates at all.

## Local setup

Requires Python 3.11 or newer.

```bash
git clone https://github.com/bivasb/headline-detective.git
cd headline-detective
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python run_local.py
```

Open [localhost:8502](http://127.0.0.1:8502). The launcher starts:
 
- Streamlit: port 8502.
- Detective agent: port 9010.
- Ticker Resolver: port 9011.

All three use loopback by default and can coexist with Ticker Gossip. Ctrl+C stops the launcher and children.

### Demo first

Choose **Free demo**, select an illustrative headline, and investigate. No credentials, provider requests or token charges. Both graphs and the real A2A transport still run. The small demo directory is not a current market database. Demo recognizes a limited set of known names; indirect candidates are included for the first example only.

### Live mode

```bash
cp .env.example .env
```

Set `OPENAI_API_KEY` and `SEC_USER_AGENT` (your own name/organization and contact email) locally. Restart the launcher and select Live. The default model is `gpt-5-nano`. Each investigation uses at most one structured model request with 2,400 output tokens, minimal reasoning and no automatic SDK retries. The SEC directory is cached in the resolver for one hour. No separate market-data subscription is required. SEC access can still be throttled or unavailable.

The source endpoint is [SEC company ticker/exchange associations](https://www.sec.gov/files/company_tickers_exchange.json). See [SEC access documentation](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data). The directory is not a relationship database and does not verify the headline. No fuzzy match is automatically promoted to a ticker, and multiple matches remain ambiguous.

## A2A communication

![A2A protocol](assets/a2a-protocol.svg)

Inspect both agent cards in your browser:

- [Detective](http://127.0.0.1:9010/.well-known/agent-card.json)
- [Resolver](http://127.0.0.1:9011/.well-known/agent-card.json)

In the UI, expand **A2A protocol trace** to inspect discovery, task and artifact events. The detective forwards lightweight resolver progress messages; its full raw nested protocol trace is not included. The request and result retain typed JSON contracts. The transport uses the official A2A SDK 0.3 JSON-RPC binding with SSE.

## Learn by building

[Step-by-step teaching guide](docs/TEACHING_GUIDE.md) explains the algorithms, reasoning boundary, A2A internals, failure modes, alternatives to agents, and an AgentCore deployment roadmap.

| Component | Source |
| --- | --- |
| UI | [app.py](app.py) |
| Graphs and conditional routing | [graphs.py](headline_detective/graphs.py) |
| Model boundary and evidence validation | [llm.py](headline_detective/llm.py) |
| Ticker resolution and SEC cache | [tools.py](headline_detective/tools.py) |
| A2A executor and Agent Cards | [server.py](headline_detective/server.py) |
| Protocol client | [a2a_client.py](headline_detective/a2a_client.py) |
| Typed contracts | [schemas.py](headline_detective/schemas.py) |

## Tests

```bash
ruff check .
pytest -q -rs
```

Tests exercise exact matching, ambiguous share classes, unknown entities, literal evidence validation, API caching, model-call budgets, conditional routing and SDK-to-SDK streaming exchanges through ASGI transports. See [validation status](VALIDATION.md).

GitHub Actions passed linting and all 26 tests, including both graphs and the A2A handoff. [View the validated run](https://github.com/bivasb/headline-detective/actions/runs/51708559766).

## Scope

Research education, not a trading signal. Headline text is user supplied; factual claims and inferred relationships are not independently verified. No quotes, portfolio recommendations, trades or broker integrations. Local tasks use in-memory storage, and the endpoints are unauthenticated; do not expose them to the Internet. The Dockerfile is a starting point, not a deployed AgentCore runtime.

MIT license.
