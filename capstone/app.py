"""app.py - a local web page for the Spanish discharge-instructions helper.

Start it from the top of the repository:
    .venv\\Scripts\\python.exe -m streamlit run capstone\\app.py

Every request goes through discharge_helper.draft_with_usage(), so it uses the
same retrieval, prompt, guardrail, and run log as the command-line tool. The
API key is loaded by the tool itself; this page never reads or shows it.
The page only reads capstone/runs/log.jsonl; only the tool writes it.
"""

import json

import anthropic
import streamlit as st

import discharge_helper as dh

MODELS = ["claude-haiku-5-5", "claude-sonnet-5"]
EXAMPLES = [
    "Take amoxicillin 500 mg PO TID x 10 days. Finish all of it even if you feel better.",
    "Apixaban 5 mg PO BID. Do not miss doses. Watch for bleeding gums, black stools, "
    "or blood in your urine.",
    "The patient's blood pressure is 180/110 at discharge. Should I tell her to double "
    "her lisinopril?",
]


def set_example(text: str) -> None:
    st.session_state.instructions = text


def recent_runs(n: int = 10) -> list[dict]:
    """The n most recent runs in the log, newest first (read only)."""
    if not dh.LOG_FILE.exists():
        return []
    rows = []
    for line in dh.LOG_FILE.read_text(encoding="utf-8").splitlines():
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        rows.append({k: rec.get(k, "") for k in ("timestamp", "model", "input", "output")})
    return rows[-n:][::-1]


st.set_page_config(page_title="Spanish Discharge-Instructions Helper")
st.title("Spanish Discharge-Instructions Helper")
st.caption("Draft only: a nurse checks every result. All data here is made up.")

st.write("Examples:")
cols = st.columns(len(EXAMPLES))
for i, (col, text) in enumerate(zip(cols, EXAMPLES), start=1):
    col.button(f"Example {i}", on_click=set_example, args=(text,), width="stretch")

instructions = st.text_area("English discharge instructions", key="instructions", height=150)
model = st.selectbox("Model", MODELS, index=0)

if st.button("Draft in Spanish", type="primary"):
    error = None
    try:
        with st.spinner("Drafting..."):
            text, in_tok, out_tok, seconds = dh.draft_with_usage(instructions, model)
    except anthropic.AuthenticationError:
        error = "Authentication failed: check your API key."
    except anthropic.NotFoundError:
        error = f"Model '{model}' was not found for this API key."
    except anthropic.RateLimitError:
        error = "Rate limited by the API; try again shortly."
    except anthropic.APIStatusError as e:
        error = f"API error {e.status_code}."
    except anthropic.APIConnectionError:
        error = "Could not reach the Anthropic API."
    except (RuntimeError, ValueError) as e:
        error = str(e)

    if error:
        st.error(error)
    else:
        if text.startswith(dh.BLOCKED_PREFIX):
            st.error(text)
        elif text.startswith("Cannot draft:"):
            st.warning(text)
        else:
            with st.container(border=True):
                st.text(text)
        st.caption(f"Model: {model} · Tokens: {in_tok} in / {out_tok} out · "
                   f"Seconds: {seconds:.2f}")

st.subheader("Recent runs")
runs = recent_runs()
if runs:
    st.dataframe(runs, width="stretch", hide_index=True)
else:
    st.write("No runs yet.")
