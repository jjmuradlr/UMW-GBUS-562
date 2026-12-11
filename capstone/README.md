# Spanish Discharge-Instructions Helper

## What It Does
When Spanish-speaking patients leave the hospital, nurses often hand them discharge instructions written in English, or translate them out loud in a rush at the bedside. Patients then go home unsure how to take a new medication, when to change a dressing, or when to call their doctor, which leads to dosing mistakes, worried phone calls, and avoidable readmissions.

This tool is for the discharging nurse. The nurse enters the patient's English discharge instructions, and the tool returns a plain-language Spanish draft, written at about a 6th-grade reading level, for the nurse to check before giving it to the patient. It retrieves approved Spanish medical terms and patient-education phrasing from the hospital's own reference documents (RAG with a Chroma vector database), and a carefully designed system prompt keeps every dose, frequency, and duration exactly as written. It refuses to make medical decisions or invent instructions. An output guardrail in code compares every number in the draft with the original instructions and blocks any draft containing a number the care team never wrote. The tool only drafts: a nurse checks every result. All data in this project is made up.

## Demo
Demo video (3-5 minutes): [Watch the demo on YouTube](https://youtu.be/o5e6IS0xOTg)

![How the Spanish discharge-instructions helper works](diagram.png)

## How to Run
These commands are for Windows (PowerShell or Command Prompt). Run them from the top folder of this repository. They call the virtual environment's Python directly, so you never need to activate it.

1. Create a virtual environment with Python 3.13 and install the packages:
```
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r capstone\requirements.txt
```
2. Give the tool your Anthropic API key. Either set the `ANTHROPIC_API_KEY` environment variable, or put the key in a file named `API-Key.txt` in the folder above this repository. Never put the key inside the repository.
3. Run one request, with the English discharge instructions in quotes:
```
.venv\Scripts\python.exe capstone\discharge_helper.py "Take amoxicillin 500 mg PO TID x 10 days. Finish all of it even if you feel better."
```
The first run builds the reference database in `capstone/chroma_db/`. This takes a little longer, and the database is not tracked by Git.

4. The tool uses claude-haiku-5-5 by default. To use a different model, add `--model`:
```
.venv\Scripts\python.exe capstone\discharge_helper.py --model claude-sonnet-5 "Take acetaminophen 650 mg every 6 hours as needed for pain."
```

5. To demo it in a browser instead, start the web page (it opens at http://localhost:8501; press Ctrl+C in the terminal to stop it):
```
.venv\Scripts\python.exe -m streamlit run capstone\app.py
```
The page sends every request through the same tool, so drafts, guardrail, and the run log work exactly as on the command line. It shows the 10 most recent runs from the log.

On macOS or Linux, use `python3.13 -m venv .venv` and `.venv/bin/python` in place of `.venv\Scripts\python.exe`.

Every request is added to `capstone/runs/log.jsonl`.
