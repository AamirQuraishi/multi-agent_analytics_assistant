import asyncio
import json
import pytest
import workflow as w
from mcp_server.engine import aggregate, read, profile

DATA = (w.ROOT / "mcp_server/sample_data/careers.csv").read_text()


def test_profile_and_immutability():
    df = read(DATA)
    before = df.copy()
    assert profile(df)["columns"]["days"]["missing"] == 1
    assert aggregate(df, "sum", "days")["rows"] == [{"value": 42}]
    assert df.equals(before)
    assert profile(read("n\n1\n1"))["duplicates"] == 1


@pytest.mark.parametrize("bad", ["a,a\n1,2", "", "one\nx,y", "a\n" + "x" * 513, "bad name\n1"])
def test_invalid_csv(bad):
    with pytest.raises(ValueError):
        read(bad)


@pytest.mark.parametrize("q", ["count by unknown", "SELECT * FROM data", "count by track; delete",
                               "run python", "total filtered by stage"])
def test_question_refused(q):
    with pytest.raises(ValueError):
        w.plan(q, ["track"])


def test_server_rechecks():
    with pytest.raises(ValueError):
        aggregate(read(DATA), "mean", "track")
    with pytest.raises(ValueError):
        aggregate(read(DATA), "count", group="not_a_column")
    with pytest.raises(ValueError):
        aggregate(read(DATA), "delete")
    with pytest.raises(ValueError):
        aggregate(read("x\n" + "\n".join(map(str, range(51)))), "count", group="x")


@pytest.mark.parametrize("question,agent,expected", [
    ("How many applications by track?", "Senior Data Analyst", {"AI": 3, "Data": 3, "Product": 2}),
    ("average days by track", "Senior Data Scientist", {"AI": 5, "Data": 6.5, "Product": 7}),
])
def test_crew_stdio(question, agent, expected):
    report = asyncio.run(w.run(DATA, question))
    assert {r["category"]: r["value"] for r in report["rows"]} == expected
    assert report["events"][0]["tools"] == ["profile_csv", "query_data"]
    assert report["events"][-1]["agent"] == agent
    assert "interview" not in json.dumps(report["events"])


def test_llm_boundary(monkeypatch):
    monkeypatch.setattr(w, "available", lambda: False)
    with pytest.raises(ValueError):
        w.plan("test", ["track"], True)
    monkeypatch.setattr(w, "available", lambda: True)
    monkeypatch.setattr(w, "local", lambda *a: {"message": {"content": "invented 999"}})
    with pytest.raises(ValueError):
        w.plan("test", ["track"], True)


def test_no_receipt(monkeypatch):
    monkeypatch.setattr(w.Crew, "kickoff", lambda self: "999")
    with pytest.raises(RuntimeError):
        w.delegate(w.plan("count", []), lambda _: {})


def test_preserve_requested_group(monkeypatch):
    monkeypatch.setattr(w, "available", lambda: True)
    monkeypatch.setattr(w, "local", lambda *a: {"message": {"content": json.dumps({"operation":"count"})}})
    assert w.plan("count by track", ["track"], True)["group"] == "track"
    with pytest.raises(ValueError):
        w.plan("mean days by track", ["track", "days"], True)
    with pytest.raises(ValueError):
        w.plan("count by unknown", ["track"], True)


def test_model_cannot_change_mean_to_total(monkeypatch):
    monkeypatch.setattr(w, "available", lambda: True)
    monkeypatch.setattr(w, "local", lambda *a: {"message": {"content": '{"operation":"sum"}'}})
    with pytest.raises(ValueError):
        w.plan("What is the average days by stage?", ["stage", "days"], True)
    with pytest.raises(ValueError):
        w.plan("sum days for offers", ["days"], True)


def test_upload_byte_boundary():
    from mcp_server.engine import read
    text = "a\n" + ("x" * 511 + "\n") * 2047 + "x" * 510
    assert len(text.encode()) == 1_048_576
    assert len(read(text)) == 2048
    with pytest.raises(ValueError, match="limits"):
        read(text + "x")
