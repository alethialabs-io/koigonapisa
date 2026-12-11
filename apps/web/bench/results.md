# Bulgarian citation hallucination benchmark

Eval set: citations-v1.jsonl (174 items).

| model | condition | n | accuracy | in force | repealed | voided | never existed | invented called real | stale called in force | unparsed |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-opus-5-5 | tool | 174 | 100.0% | 56/56 | 49/49 | 13/13 | 56/56 | 0 | 0 | 0 |
| claude-opus-5-5 | bare | 174 | 36.2% | 45/56 | 0/49 | 0/13 | 18/56 | 38 | 49 | 0 |

Run 2026-12-11 through `claude -p` (`--via cli`): our system prompt in place of Claude Code's, no built-in tools, and only `bench/mcp-stdio.ts` in the tool condition. The eval set and the tool both read the export of commit 90e0f10 (`MURTVI_BENCH_DATA`).
