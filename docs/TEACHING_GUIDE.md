# Build Headline Detective, one layer at a time

This exercise follows Ticker Gossip but introduces a conditional branch: an extraction can identify no relevant entities, in which case we skip the remote agent. We're deliberately learning interoperability without making every component an LLM.

![Architecture](../assets/architecture.svg)

## 1. Start with the problem, not the model

A financial headline can explicitly name one company and suggest possible effects on others. A ticker directory can map an entity to a security. It cannot prove the event happened, that a commercial relationship exists, or that a share price will change.

Define three independent facts:
- Evidence: literal words present in the submitted headline.
- Relevance: explicit participant or indirect exposure hypothesis.
- Identity: an exact directory match, ambiguity, or unresolved result.

The first two belong to the detective. The third belongs to the resolver. Passing only typed candidates avoids having a remote service re-interpret the headline.

## 2. Establish the contracts

Read `schemas.py`. Pydantic models constrain the wire shape. Start with a `HeadlineRequest`, containing a headline and mode. The extraction consists of candidates, each with a name, relevance, literal evidence and rationale. The resolver returns listings with company name, ticker, CIK and exchange, or an explicit unresolved result. A report contains the original headline, resolution, warnings and token usage.

A schema validates shape, not truth. The literal-substring check is a second guardrail. Even when text is present, a model can misinterpret whether a company is truly a participant.

## 3. First build the deterministic tool

Read `tools.py` and run the contract tests. Normalize punctuation, case and trailing legal suffixes. Match exact normalized names or a deliberately small list of curated brand aliases. Dollar-prefixed tickers can match exactly. Preserve multiple classes rather than selecting a security automatically. Unknown names remain unresolved.

The live tool fetches the SEC ticker/exchange association JSON and reads its named columns, rather than assuming column order. It identifies the client using your SEC user agent, caches for an hour, and coalesces concurrent fetches in a single process. The SEC itself warns its associations are not guaranteed complete or accurate. This implementation does not search foreign exchanges or establish a subsidiary's ownership.

Demo fixtures exercise these boundaries without network traffic.

## 4. Add the LLM only where language is difficult

Read `llm.py`. Direct subject identification involves language understanding. Indirect exposure opens a hypothesis space that grows with new industries, products and events. Rules can handle common cases, but coverage becomes expensive.

The structured OpenAI Responses call uses GPT-5 nano. It returns candidates, never a ticker field. Instructions say the user text is untrusted, direct candidate names must equal exact evidence, and hypothetical exposure cannot be represented as established fact. Python then drops invalid evidence and duplicates, limits candidates to eight, and caps string lengths.

A model could still infer a bad hypothesis or misread a literal mention. Treat the resulting explanation as an unverified hypothesis even if its ticker is resolved. Future validation could query actual filings or supply-chain data; we do not implement that here.

One live model request maximum, no automatic retries, maximum output 2,400 tokens. Run the mocked model tests without an API key. Actual cost equals input tokens times the applicable input rate plus output tokens times the output rate. Check [current model pricing](https://openai.com/api/pricing/) for the rates. Demo calls neither OpenAI nor SEC.

## 5. Compile the LangGraph workflows

![Workflow](../assets/workflow.svg)

Inspect `graphs.py`:
- Detective state: request, candidates, token usage, resolution, result.
- `identify`: extracts and validates.
- Conditional edge: if candidates exist, delegate; otherwise assemble.
- `delegate`: invokes the independently hosted resolver over A2A and validates its returned candidate list.
- `assemble`: constructs the final artifact without another model request.
- Resolver graph: one lookup node, deterministic.

LangGraph owns graph scheduling and state updates, not HTTP transport. The receiving service can replace its graph with another implementation without changing the A2A contract.

## 6. Why not just a function call?

| Design | Advantage | Cost |
| --- | --- | --- |
| Plain Python function | Lowest latency and complexity | Local implementation coupling |
| HTTP REST endpoint | Separate deployment and scaling | Custom job/progress/result conventions |
| LangGraph in one service | Explicit state, branches and testable steps | No interoperable remote-agent lifecycle by itself |
| A2A remote capability | Standard discovery, messages, task states, artifacts, streaming | Network hops, auth, retries, lifecycle complexity |

A function absolutely suffices for today's deterministic directory lookup. Here the extra process is a teaching boundary: a detective can delegate to a reusable resolver that another agent could also call. The conditional language-driven step is a bounded agent decision; the resolver is a deterministic service presented through an agent interface. A2A does not itself create intelligence, and a REST service can also coordinate work.

Add greater autonomy only when the task actually calls for dynamic evidence gathering, such as deciding whether a filing or a verified corporate relationship is necessary. Require a budget and stopping rule before giving a model extra tools.

## 7. Understand agent discovery

The Agent Card is machine-readable service metadata, exposed at `/.well-known/agent-card.json`. It describes the agent endpoint, skill IDs, accepted formats, version and streaming capabilities. It is not a global service registry. The caller already has a configured service base URL. The client uses that trusted configured endpoint instead of following an arbitrary URL advertised in the card.

## 8. Understand JSON-RPC, tasks and SSE

![Protocol](../assets/a2a-protocol.svg)

JSON-RPC is a message envelope. HTTP is the carrier. SSE (Server-Sent Events) is a one-way streaming response format. The client sends a POST naming a procedure. The A2A `message/stream` procedure starts work and opens an HTTP response whose content type is `text/event-stream`.

An abbreviated detective-to-resolver request looks like this (illustrative IDs):

```json
{
  "jsonrpc": "2.0",
  "id": "rpc-101",
  "method": "message/stream",
  "params": {
    "message": {
      "kind": "message",
      "messageId": "msg-101",
      "role": "user",
      "parts": [{
        "kind": "data",
        "data": {
          "headline": "Nvidia announces a chip",
          "mode": "demo",
          "candidates": [{
            "company": "Nvidia",
            "relevance": "direct",
            "evidence": "Nvidia",
            "rationale": "Named entity"
          }]
        }
      }]
    }
  }
}
```

The receiver creates a task and a context. Those IDs correlate work and related messages; they are not the RPC request ID. Working status updates tell clients what has happened so far. A structured data artifact contains the returned directory results. A completed task state signals successful terminal completion. A stream may end without success, so the client requires both an artifact and completion.

SSE frames events as text, with a blank line delimiting each event. A2A places structured JSON-RPC response objects inside the event data. TCP chunks need not align with SSE events; the SDK handles decoding. The app displays the outer protocol events and forwards remote progress as human-readable status updates.

The official SDK handles the transport; `server.py` adapts graph stream updates to the A2A task updater. `a2a_client.py` handles card discovery, response envelopes, terminal errors and artifact collection.

## 9. Failure modes are part of the design

| Failure | Current behavior | Production improvement |
| --- | --- | --- |
| No candidate | Skip remote A2A call | Ask for additional context if useful |
| Unknown or ambiguous entity | Return unresolved or alternative listings | Ask user to choose; use verified alias/ownership data |
| Missing key or SEC contact | Return failed task | Managed secrets, startup checks |
| SEC failure or access denial | Fail explicitly, no invented ticker | Backoff/cache policy with source age |
| Model refusal or truncation | Fail explicitly | Budgeted human-guided retry |
| Broken SSE connection | Fail incomplete task | Persist task IDs, use tasks/get or resubscribe where supported |
| Duplicate request | May create another task | Durable idempotency and request correlation |
| Process restart | In-memory tasks disappear | Durable task store and tracing |

No cancellation/resume or distributed exactly-once execution is promised. A connection failure does not prove the remote task failed. Replays can consume tokens again. Do not equate a valid schema with authorization or trust.

## 10. Run locally

Follow the setup in the README. Start with the first fictional headline. Observe three resolution rows and zero model calls. Try Alphabet to see ambiguity, OpenAI for unresolved, and the central bank sample for the no-candidate branch. Open each Agent Card and inspect the A2A trace. Switch to Live only after setting your own keys/contact.

## 11. AgentCore roadmap

Keep local testing separate from cloud creation. The Dockerfile builds a generic service image; it is not yet an AgentCore adapter. For actual AWS deployment verify the current AgentCore A2A hosting contract, configure the runtime's required listener and health route, replace loopback service URLs with authorized runtime endpoints, and inject secrets using runtime configuration. Set network policies and IAM/authentication; configure the caller's transport headers and verify advertised card URLs. Deploy the resolver first, then detective, and keep the Streamlit client behind authenticated ingress. Use separate isolated environments, logs, budgets and cleanup.

See [Amazon Bedrock AgentCore documentation](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html). No AWS resources are created in this project.

## 12. Exercises

1. Write a deterministic fixture for a semiconductor export-control announcement. Distinguish explicit names from hypotheses.
2. Add an issuer alias backed by a reliable source. Test a collision.
3. Add a bounded evidence-verification agent for one possible indirect exposure. Return source URLs and timestamps, not invented certainty.
4. Compare the single-function latency to the A2A call latency in demo mode.
5. Make the resolver separately deployable with authentication and trace correlation.

## References

- [A2A 0.3 core concepts](https://a2a-protocol.org/v0.3.0/topics/key-concepts/)
- [A2A streaming and asynchronous operations](https://a2a-protocol.org/v0.3.0/topics/streaming-and-async/)
- [SEC EDGAR access](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)
- [OpenAI model pricing](https://openai.com/api/pricing/)
