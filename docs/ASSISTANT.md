# RoadLens Assistant

## Coverage and response types

The Assistant answers from the published RoadLens release and fixed analytical tools. Karnataka district and police-unit totals cover 2020–2024. The only forecast target in the release is an untested 2025 forecast. Historical totals are not predictions, and the forecast is not an observed 2025 outcome. A question asking for a forecast outside 2025 is rejected with the available coverage. Historical trend requests can filter to an inclusive year range within 2020–2024. Unsupported locations such as London or Pune do not fall back to a Karnataka aggregate.

The Assistant can explain the preferred previous-year count baseline and the Lasso research model, provide district comparisons and trends, describe the Weather & Traffic page, and explain separate Great Britain STATS19 severity research. Great Britain severity remains research-only and is not validated for Karnataka; severity prediction serving stays disabled. Weather variables are not inputs to accident forecasting.

## Request flow

1. `backend/services/assistant_tools.py` parses a bounded subset of question intents and calls allowlisted project data readers. It does not execute SQL, code, provider-selected arguments or unrestricted queries.
2. `backend/services/assistant.py` constructs the response, citations, release versions, uncertainty note and follow-up context. Unsupported/clarification answers never call a provider.
3. If and only if `ROADLENS_LLM_ENABLED=1`, a provider and model are explicitly configured, and the matching backend key exists, `backend/services/llm.py` may request an explanatory summary. It receives a serialized verified tool result, not the raw question or conversation history.
4. The generated object must contain only `summary`, `explanation` and `evidence_refs`, cite the fixed result reference `R1`, remain within output limits and contain no numeric value absent from the verified evidence. Malformed, ungrounded, oversized, invalid or failed provider responses leave the deterministic answer in place.
5. The frontend displays provider prose as text, alongside the deterministic answer and server-selected source citation. It never treats generated prose as a new dataset result.

Provider endpoints are fixed to the supported OpenAI and Gemini APIs, model identifiers are validated, redirects are refused, request timeouts and response sizes are bounded, and credentials are sent in headers. Keys are read only by the backend. Provider use can incur charges; it is disabled by default. No paid provider call was made for testing.

## Offline mode

The static site has a separate deterministic implementation in `files/roadlens-site/assistant-tools.js`, backed by the bundled, versioned snapshot. It has no provider configuration and makes no Assistant network request. Unsupported locations, range filters and forecast target semantics match backend behavior. Clear and sign-out remove in-tab conversation state.

## Reports and citations

The backend report endpoint recomputes deterministic tool output with provider generation disabled. JSON, HTML and PDF reports include the question, verified analysis, chart table when available, period, source, model/data versions, limitations and citations. The browser can also export the current conversation as plain text. Provider prose is not used as a report fact.

## Validation and limits

See `tests/test_assistant_phase6.py` and `tests/browser/assistant.mjs` for unsupported geography, historical range filtering, forecast horizon distinction, prompt-injection attempts, mocked provider schemas/failures, offline mode, responsive layouts, accessibility and report downloads.

The intent parser is deliberately bounded and is not a general-purpose conversational database interface. Some natural-language formulations may produce a clarification or unsupported response. Provider prose is validated structurally and numerically, but a language model can still phrase a non-numeric interpretation incorrectly; the deterministic answer and cited data remain the authoritative values. No sensitive user question or personal data should be entered into optional provider mode.
