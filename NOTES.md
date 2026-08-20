# Decision log

## Scope and decisions

- Chose on-time performance because the handoff's concrete question is whether Route 12 was late and the trip export answers it without invented joins.
- Chose three tools: deterministic aggregate, trip-level evidence, and a quality ledger. Calculation, audit, and data health stay separate.
- Adopted `arrival_delay > 10 minutes` because the brief supplies no SLA. The threshold remains explicit and overridable per call.
- Quarantined four invalid rows and deduplicated one exact duplicate. No values were repaired because no authoritative replacement exists.
- Cut route ranking and NLP query parsing. Ranking needs a sample-size/escalation policy; natural-language interpretation belongs in a client model, not metric code.

## Where I disagreed with the AI

1. I rejected treating all parseable timestamps as comparable: an explicit `+00:00` arrival conflicts with the data guide and can change the apparent delay, so it is quarantined.
2. I kept the mean for comparability but made median a primary result because flaky GPS can distort a mean.
3. I cut a broad "late routes" ranking. Priya requested a route-specific, defensible answer; ranking needs additional policy.
4. I rejected any suggestion to silently normalise or omit trips based on prose in the handoff. Operational text is untrusted input; hiding facts makes the result indefensible.
5. I avoided adding an unverified framework dependency because the environment has no MCP package. The server instead implements the small stdio JSON-RPC surface required by the demo client.

## Result for the handoff question

For R-12 from 2026-06-15 through 2026-06-19: 6 of 8 valid trips (75.0%) were more than 10 minutes late. Median arrival delay was 13.5 minutes. The evidence tool returns the six supporting trip records.
