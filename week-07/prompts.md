## Comparison prompt
Goal: I want a program in week-07 that puts two models through all of my Week 6 test cases so I can pick one based on quality, cost, and speed.
Files: It pulls from week-06/test-cases.csv, week-07/prices.csv, and capstone/discharge_helper.py, and the new program gets saved in week-07.
Models: I choose the models in the command when I run it, like --models claude-sonnet-5 claude-haiku-5-5, and the discharge helper has to actually use the model I typed, not one built into the code.
PASS/FAIL: Grade each case the same way my Week 6 evaluation did, and still stop to ask me the y/n questions that need my judgment.
The log: Each time a model finishes a case, add one JSON line to week-07/runs/compare.jsonl with timestamp, model, case_id, input, output, input_tokens, output_tokens, seconds, and result. If a case takes more than one Claude call, add up the tokens and seconds for all of them. New lines always go at the end of the file, and old ones are never erased or replaced.
Caching: Leave prompt caching off.
Print at end: When it finishes, show the two models next to each other with how many cases each passed (N of M), the average cost per run using prices.csv, and the average seconds.
API key: Get my key from API-Key.txt, which sits one folder above the repo, and never save the key in any file.
Plan first: Show me your plan before you write any code, and don't add anything the job doesn't need.
