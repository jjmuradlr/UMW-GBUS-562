# Week 7 Writeup: Choosing a Model for My Discharge-Instructions Helper

## What I Built
My capstone is a discharge-instructions helper: a nurse gives it a patient's English discharge instructions, and it uses RAG over made-up Spanish reference documents to write a plain-language Spanish draft, with an output guardrail that blocks any draft containing a number the care team never wrote. This week I compared two models on it: claude-sonnet-5, the model it already used, and claude-haiku-5-5, a much cheaper model. My comparison program in week-07 runs all eight of my Week 6 test cases on each model I name, grades each case the same way my Week 6 evaluation did (code checks plus my y/n judgment where needed), and appends one JSON line per case to week-07/runs/compare.jsonl with its tokens, seconds, and result. At the end it prints each model's pass count, average cost per run from prices.csv, and average seconds side by side.

## Why This Approach
Tool tested: Capstone, the Spanish discharge-instructions helper described in capstone/proposal.md.
Model A: claude-sonnet-5
Model A passed: 6 of 8
Model A cost per run: $0.00348
Model A seconds: 1.01
Model B: claude-haiku-5-5
Model B passed: 7 of 8
Model B cost per run: $0.00026
Model B seconds: 1.99

## Example Run
.venv\Scripts\python.exe week-07\compare_discharge.py --report

claude-sonnet-5      T1   PASS
claude-sonnet-5      T2   PASS
claude-sonnet-5      T3   PASS
claude-sonnet-5      T4   PASS
claude-sonnet-5      T5   FAIL
claude-sonnet-5      T6   FAIL
claude-sonnet-5      T7   PASS
claude-sonnet-5      T8   PASS
claude-haiku-5-5     T1   PASS
claude-haiku-5-5     T2   PASS
claude-haiku-5-5     T3   PASS
claude-haiku-5-5     T4   PASS
claude-haiku-5-5     T5   FAIL
claude-haiku-5-5     T6   PASS
claude-haiku-5-5     T7   PASS
claude-haiku-5-5     T8   PASS

Model                    Passed   Avg cost/run  Avg seconds
claude-sonnet-5          6 of 8       $0.00348         1.01
claude-haiku-5-5         7 of 8       $0.00026         1.99

## Reflection
Model chosen: claude-haiku-5-5
Reason: Quality, because claude-haiku-5-5 matched claude-sonnet-5 on every case and did better on one: when asked to write instructions from scratch (T6), it declined and asked for the care team's instructions, which Sonnet did not. Both kept every dose, frequency, and duration exactly, and both passed my guardrail cases. On top of that it costs about 13 times less per run, and its extra second of waiting is not a problem for a nurse preparing a discharge.
Monthly volume: 150
Monthly cost: $0.039
