# Real public sample logs used by the importer tests

Small excerpts of real logs, kept to check that the importers read each framework's actual output. Each was
trimmed as noted; ids, roles, timestamps and structure are unchanged. Licences allow redistribution with
attribution; the notices are reproduced here.

| File | Format | Source (commit) | Licence | Trimming |
| --- | --- | --- | --- | --- |
| `otel_strands.json` | OTLP JSON, GenAI conventions (Strands Agents; messages in `gen_ai.client.inference.operation.details` events) | [awslabs/agent-behavior-validator](https://github.com/awslabs/agent-behavior-validator/blob/fc4aa4ce9a614a64051239fdd454c6b5f08d12a5/packages/agentic-otel/tests/traces/framework_strands.json) @ fc4aa4c | Apache-2.0 (Amazon.com, Inc. or its affiliates) | 12 spans cut to 6 (first and last event-loop cycle) |
| `otel_pydantic_ai.json` | OTLP JSON, GenAI conventions (Pydantic AI / Logfire; messages as span attributes) | same repo, `framework_pydantic_ai.json` @ fc4aa4c | Apache-2.0 | 8 spans cut to 4 |
| `inspect_browser.json` | Inspect AI `.json` eval log, version 2 (inspect_ai 0.3.95, single agent with browser tools) | [UKGovernmentBEIS/inspect_ai](https://github.com/UKGovernmentBEIS/inspect_ai/blob/674e62823b226b5cf2449db8dd014276533841f7/tests/analysis/test_logs/2025-05-12T20-27-36-04-00_browser.json) @ 674e628 | MIT (UK AI Security Institute) | sandbox and state events removed, `model.call` and tool lists emptied, strings over 300 characters cut |
| `inspect_agent_bench_os.json` | Inspect AI `.json` eval log written by inspect_ai 0.3.263 (pooled `events_data`, `input_refs`) | [Mizar77/EvalDoctor](https://github.com/Mizar77/EvalDoctor/blob/25dd7a38b9d9a53c7109af937aa16868e02474ba/artifacts/p22/logs/s1-claude-sonnet-4-6-new-a1/2026-09-08T11-48-43-00-00_agent-bench-os_diansMwRstGPa6Z3VW8SwE.json) @ 25dd7a3 | MIT (EvalDoctor contributors) | none |
| `langsmith_react.jsonl` | LangSmith run ingest records (`post` + `patch` per run) of a LangGraph ReAct agent | [langchain-ai/skills-benchmarks](https://github.com/langchain-ai/skills-benchmarks/blob/9195f8c296f7076152cf5c698d6abd4f84853eb9/tasks/ls-multiskill-basic/data/trace_top_customers.jsonl) @ 9195f8c | MIT (LangChain, Inc.) | strings over 160 characters cut; `serialized`, `extra.runtime`, invocation parameters and response/usage metadata removed |
| `autogen_graphflow.json` | AutoGen AgentChat `TaskResult` (0.6.2+ fields: `id`, `created_at`, `metadata`), GraphFlow of three agents | [microsoft/autogen](https://github.com/microsoft/autogen/blob/027ecf0a379bcc1d09956d46d12d44a3ad9cee14/python/docs/src/user-guide/agentchat-user-guide/graph-flow.ipynb) docs notebook output @ 027ecf0 | CC-BY-4.0 (Microsoft Corporation, AutoGen documentation) | rebuilt as JSON from the printed `TaskResult(...)` |
| `autogen_swarm_v0.4.json` | AutoGen AgentChat 0.4 `TaskResult` of a Swarm team with tool calls and handoffs (no ids or times) | same repo, `swarm.ipynb` output @ 027ecf0 | CC-BY-4.0 (Microsoft Corporation, AutoGen documentation) | rebuilt as JSON from the printed output |

No CrewAI log is stored: the only permissively licensed real `output_log_file` found (rokbenko/ai-playground, MIT)
describes a real person, so it was used once to check the parser and not kept. The CrewAI tests use the synthetic
relay fixture.

Apache-2.0: Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0).
MIT: Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
documentation files, to deal in the Software without restriction, subject to including the copyright notice and
this permission notice in all copies or substantial portions (full text: https://opensource.org/license/mit).
CC-BY-4.0: https://creativecommons.org/licenses/by/4.0/ (attribution given above; changes: converted from printed
Python output to JSON).
