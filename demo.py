"""Streamlit Community Cloud entry point. No user files or free-form prompts."""
from pathlib import Path
import runpy

runpy.run_path(str(Path(__file__).with_name("app.py")), init_globals={"PUBLIC_DEMO": True})
