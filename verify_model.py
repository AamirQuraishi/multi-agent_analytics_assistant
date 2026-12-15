"""Local six-question integration check. Only the fictional example is used."""
import asyncio
import json
from workflow import ROOT, MODEL, available, run

COUNTS = {"AI": 3, "Data": 3, "Product": 2}
CASES = [
    ("How many applications by track?", COUNTS),
    ("average days by track", {"AI": 5, "Data": 6.5, "Product": 7}),
    ("count by track", COUNTS),
    ("What is the average days by stage?", {"offer": 25/3, "screen": 3.5, "interview": 5}),
    ("What is the maximum days by track?", {"AI": 8, "Data": 7, "Product": 10}),
    ("How many rows by stage?", {"offer": 3, "screen": 3, "interview": 2}),
]

if __name__ == "__main__":
    if not available():
        raise SystemExit("Configured local model unavailable")
    text = (ROOT/"mcp_server/sample_data/careers.csv").read_text()
    outcomes = []
    for question, expected in CASES:
        report = asyncio.run(run(text, question, True))
        actual = {r.get("category"): r["value"] for r in report.get("rows", [])}
        state = "declined" if "error" in report else "correct" if actual == expected else "wrong"
        outcomes.append(dict(question=question, state=state, expected=expected, actual=actual,
                             reason=report.get("error")))
    output = json.dumps(dict(model=MODEL, results=outcomes), indent=2)
    print(output)
    (ROOT/"docs/model-check.json").write_text(output)
    if any(row["state"] == "wrong" for row in outcomes):
        raise SystemExit(1)
