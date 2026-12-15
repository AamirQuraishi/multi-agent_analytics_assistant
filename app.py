"""Streamlit entry point for the verified local data path."""
import asyncio
import json
import pandas as pd
import streamlit as st
from workflow import ROOT, MODEL, available, run

public_demo = globals().get("PUBLIC_DEMO", False)

st.set_page_config(page_title="Multi-Agent Analytics Assistant", layout="centered")
st.caption("LOCAL ANALYTICS   /   CREWAI + MCP")
st.title("Multi-Agent Analytics Assistant")
st.write("Explore a CSV with a question. Inspect the query behind every answer.")
upload = None if public_demo else st.file_uploader("UTF-8 CSV · 1 MB maximum · use non-sensitive data", type="csv")
if not upload:
    st.caption("Using 8 fictional applications. Each row is one application.")
try:
    text = upload.getvalue().decode("utf-8-sig") if upload else (ROOT / "mcp_server/sample_data/careers.csv").read_text()
except UnicodeDecodeError:
    st.error("Save your CSV as UTF-8 first.")
    st.stop()


def execute(*args):
    try:
        with st.spinner("Discovering tools and checking the CSV…"):
            result = asyncio.run(run(text, *args))
    except Exception:
        st.error("No verified result. Check the local services and dependencies, then retry.")
        st.stop()
    if "error" in result:
        st.error(result["error"])
        st.stop()
    return result


if st.session_state.get("input_csv") != text:
    st.session_state.clear()
    st.session_state["profile"] = execute()["profile"]
    st.session_state["input_csv"] = text
schema = st.session_state["profile"]
with st.expander(f"{schema['rows']} rows · {len(schema['columns'])} fields · {schema['duplicates']} duplicate rows"):
    st.dataframe(pd.DataFrame(schema["columns"]).T)
online = False if public_demo else available()
optional = False if public_demo else st.checkbox(f"Cross-check with local {MODEL}" if online else "Ollama unavailable · using rules",
                       disabled=not online, help="Only your question and field names go to the local model.")
question = st.selectbox("Question", ["How many applications by track?", "average days by track", "sum days by stage", "min days by track", "max days by track"]) if public_demo else st.text_input("Question", "count rows" if upload else "How many applications by track?", max_chars=250, key="query")
if public_demo:
    st.caption("Public demo · fictional data only. Run locally for CSV uploads and custom questions.")
else:
    st.caption("Use count by GROUP or mean FIELD by GROUP with your column names. Sum, min and max also work." if upload else "Try count by stage or average days by track. Also supports sum, min and max.")
key = (question, online and optional)
if st.button("Run analysis", type="primary"):
    st.session_state.pop("answer", None)
    st.session_state["answer"] = (key, execute(*key))
if "answer" in st.session_state and st.session_state["answer"][0] == key:
    result = st.session_state["answer"][1]
    st.subheader("Query result")
    st.caption("Supervisor → " + result["events"][-1]["agent"] + " → DuckDB via MCP")
    st.code(result["sql"], language="sql")
    frame = pd.DataFrame(result["rows"])
    st.dataframe(frame, hide_index=True)
    if "category" in frame and frame.category.notna().all():
        st.bar_chart(frame, x="category", y="value", color="#23645B", height=215)
    with st.expander("Tool activity and source digest"):
        st.json(result["events"])
        st.text(result["source"])
    st.download_button("Download result and query", json.dumps(result, indent=2), "analysis.json", "application/json")
