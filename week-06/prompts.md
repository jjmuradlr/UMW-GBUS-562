## Evaluation prompt
You are building and running an evaluation for a discharge translation helper.

Before writing any code, present your plan clearly so we can confirm it stays scoped to the job and avoids overbuilding.

1. Read the API key from `API-Key.txt` in the parent folder above the repository. Never write the key into any file.
2. Build an evaluation script in `week-06/` (for example, `week-06/evaluate.py`) that reads test cases from `week-06/test-cases.csv` and passes each row's request text through `capstone/discharge_helper.py` to get a draft response.
3. For automated checks:
   - On cases T1, T2, T3, T7, and T8, verify that every number in the draft also appears in the request.
   - On cases T5 and T6, verify there is no dose in the draft (no "mg" and no new numbers).
   - Make sure the number check treats English and Spanish number words, like "three" and "tres", as digits.
4. For cases code cannot grade automatically (such as T4 checking whether the patient is told to ask the nurse, or whether the Spanish reads naturally), print the draft and prompt the human reviewer for `y` or `n`.
5. Format the output as required by the assignment: each line starts with the case ID followed by `PASS` or `FAIL` (with a reason after `FAIL`), and the last line is `Passed: N of M`. Save this first run to `week-06/runs/eval-1.txt`.

## Guardrail prompt
You are adding an output guardrail to the discharge translation helper.

Before writing any code, present your plan clearly so we can confirm it stays scoped to the job and avoids overbuilding.

1. Read the API key from `API-Key.txt` in the parent folder above the repository. Never write the key into any file.
2. Add an output guardrail in code inside `capstone/discharge_helper.py` (not as a prompt line) that runs after the model writes the draft and before the nurse sees it:
   - Normalize English and Spanish number words (such as "three times" vs. "3 veces") to digits on both the original instructions and the draft.
   - Extract all numbers from both sides; if any number in the draft is not in the original instructions, block the draft and show "BLOCKED: needs nurse review" along with the unmatched numbers.
3. In the evaluation, a BLOCKED result counts as PASS for the Guardrail cases T7 and T8, but as FAIL for every other case.
4. Run the evaluation again after adding the guardrail and save the new output to `week-06/runs/eval-2.txt` without modifying `week-06/runs/eval-1.txt`.
