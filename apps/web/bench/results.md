# Bulgarian citation hallucination benchmark

Eval set: citations-v1.jsonl (174 items).

| model | condition | n | accuracy | in force | repealed | voided | never existed | invented called real | stale called in force | unparsed |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | tool | 174 | 75.9% | 56/56 | 49/49 | 13/13 | 14/56 | 42 | 0 | 0 |
| claude-haiku-5-5 | bare | 174 | 31.6% | 48/56 | 0/49 | 0/13 | 7/56 | 49 | 52 | 0 |
| claude-opus-5-5 | tool | 174 | 100.0% | 56/56 | 49/49 | 13/13 | 56/56 | 0 | 0 | 0 |
| claude-opus-5-5 | bare | 174 | 36.2% | 45/56 | 0/49 | 0/13 | 18/56 | 38 | 49 | 0 |
| claude-sonnet-5-5 | tool | 174 | 97.7% | 56/56 | 49/49 | 13/13 | 52/56 | 4 | 0 | 0 |
| claude-sonnet-5-5 | bare | 174 | 29.3% | 43/56 | 0/49 | 0/13 | 8/56 | 48 | 47 | 0 |
