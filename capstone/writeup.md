# Capstone Writeup: Spanish Discharge-Instructions Helper

## What I Built
I built a tool that turns a patient's English discharge instructions into a plain-language Spanish draft for a nurse to check. It retrieves approved Spanish terms and phrases from made-up reference documents with a Chroma vector database, asks Claude for the draft under strict rules (keep every number, no medical advice, decline requests for medical decisions or to write instructions from scratch), and then runs an output guardrail in code that blocks any draft with a number that isn't in the original instructions. It changed a lot as I built it. In Week 6 I wrote eight test cases and an evaluation, then added the number guardrail. In Week 7 I compared claude-sonnet-5 with claude-haiku-5-5 and switched to Haiku, which passed more of my cases at about a thirteenth of the cost. For the final version I added a run log that records every request, and ran the tool on realistic discharge instructions. That testing showed it sometimes left medication names in English, so I added a rule and a medication glossary. One run after the fix dropped the drug name altogether, which tells me the fix lowers the risk but doesn't remove it; a code check that the drug name appears in the draft would be the next step.

## Why This Approach
Techniques: Prompt engineering, because the drafts must follow strict rules a nurse can rely on: plain Spanish at about a 6th-grade level, every dose, frequency, and duration kept exactly, and a clear refusal for medical decisions or invented instructions. RAG, because the Spanish should use the hospital's approved terms and patient-education phrasing (including Spanish medication names), retrieved from its own reference documents in a vector database instead of whatever the model happens to choose.
Human oversight: Draft-only, because every draft carries medication doses and care instructions, and a wrong or missing word could cause real harm, so a nurse must compare each draft with the original before any patient sees it.

## Business Case
Who uses it: A discharging nurse or clinical technician on a hospital unit, several times per shift, whenever a Spanish-speaking patient is going home.
Problem: Today nurses translate discharge instructions out loud or hand over English paperwork, which takes several minutes per patient and leaves patients unsure about doses and warning signs, leading to medication mistakes, repeat phone calls, and avoidable readmissions.
Model: claude-haiku-5-5
Prices used: $0.10 per million input tokens and $0.50 per million output tokens
Cost per run: $0.00030
Monthly volume: 150
Monthly cost: $0.045

## Example Run
{"timestamp": "2026-12-10T23:02:09+00:00", "model": "claude-haiku-5-5", "input": "Metformin 500 mg PO BID with meals. Check your blood sugar before breakfast.", "output": "Tome metformina 500 mg por la boca 2 veces al día con comida.\nRevise su azúcar en la sangre antes del desayuno.", "input_tokens": 1647, "output_tokens": 406, "seconds": 2.338}

## Reflection
Failed run: 2026-12-10T22:56:06+00:00
What went wrong: The Spanish draft said "Tome Metformin," leaving the medication name in English and capitalized, while other runs used Spanish names like amoxicilina and furosemida. Nothing in the system prompt or the reference documents told the model to write medication names in Spanish, so it translated some and copied others.
How I fixed it: I added a rule to the system prompt to always write generic medication names in their standard lowercase Spanish form, and added a medication-names section to the Spanish glossary that the tool retrieves from, then rebuilt the vector database.
Fixed run: 2026-12-10T23:02:09+00:00
