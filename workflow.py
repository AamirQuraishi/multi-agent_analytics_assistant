"""Constrained CrewAI delegation over one private stdio MCP connection."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

os.environ["CREWAI_DISABLE_TELEMETRY"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"
from crewai import Agent, BaseLLM, Crew, Process, Task
from crewai.tools import tool
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import requests
import yaml
from mcp_server.engine import NAME, compile_query

ROOT = Path(__file__).resolve().parent
MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
URL = "http://127.0.0.1:11434/api/"


def local(path, body=None):
    with requests.Session() as session:
        session.trust_env = False
        response = session.request("POST" if body else "GET", URL + path, json=body,
                                   allow_redirects=False, timeout=(2, 45))
        if response.status_code != 200:
            raise ValueError("Local model unavailable")
        return response.json()


def available():
    try:
        return MODEL in {row["name"] for row in local("tags")["models"]}
    except (requests.RequestException, ValueError, TypeError, KeyError):
        return False


def plan(question, columns, ollama=False):
    q = question.strip().lower().rstrip("?")
    if not 1 <= len(q) <= 250:
        raise ValueError("Enter a question up to 250 characters")
    q = re.sub(r"^(?:what is |show me |give me |calculate )(?:the )?", "", q)
    q = re.sub(r"^maximum ", "max ", q)
    q = re.sub(r"^minimum ", "min ", q)
    if ollama:
        if not available():
            raise ValueError("Start Ollama with the configured model or choose rules")
        original = q
        q, separator, grouping = q.partition(" by ")
        if separator and (grouping not in columns or not re.fullmatch(NAME, grouping)):
            raise ValueError("Unknown grouping. Use by followed by a single field.")
        if re.search(r"\b(where|only|except|exclude|filter|with|without|whose|if|over|under|and|or)\b", q):
            raise ValueError("Filters and compound questions are unsupported.")
        # Constrain translation to one operation. Resolve identifiers from the question.
        choices = ["count", "mean", "sum", "min", "max", "unsupported"]
        schema = {"type": "object", "properties": {"operation": {"type": "string", "enum": choices}},
                  "required": ["operation"], "additionalProperties": False}
        instruction = ("Choose the requested aggregate. How many means count. "
                       "Average means mean. Total of a numeric field means sum. "
                       "Reject unrelated questions, filters, predictions and compound tasks as unsupported.")
        raw = local("chat", dict(model=MODEL, stream=False, format=schema,
                                 options={"temperature": 0, "num_predict": 32, "seed": 42},
                                 messages=[dict(role="system", content=instruction),
                                           dict(role="user", content=q)]))["message"]["content"]
        try:
            operation = json.loads(raw)["operation"]
        except (KeyError, TypeError, ValueError):
            raise ValueError("Invalid model plan") from None
        fields = set(re.findall(NAME, q)) & set(columns)
        if operation == "count":
            q = "count"
        elif operation in choices[1:5] and len(fields) == 1:
            q = operation + " " + fields.pop()
        else:
            raise ValueError("Use a single supported operation and name its field.")
        if separator:
            q += " by " + grouping
    match = re.fullmatch(rf"(?:(?:how many|count)(?: rows| applications)?|(mean|average|sum|min|max) ({NAME}))(?: by ({NAME}))?", q)
    if not match:
        raise ValueError("Try count rows or mean followed by a numeric field. Filters are unsupported.")
    op, measure, group = match.groups()
    args = dict(operation="mean" if op == "average" else op or "count", column=measure or "", group=group or "")
    compile_query(columns, **args)
    if ollama:
        try:
            explicit = plan(original, columns)
        except ValueError:
            raise ValueError("Unconfirmed intent. Use an explicit aggregate and field.") from None
        if args != explicit:
            raise ValueError("Model disagreed with the explicit question. Try rules.")
    return args


class ToolPolicy(BaseLLM):
    """Two-step deterministic ReAct policy. It never fabricates an answer."""
    action: str
    payload: dict
    issued: bool = False

    def call(self, messages, **kwargs):
        if self.issued:
            return "Final Answer: See the verified tool receipt."
        self.issued = True
        return f"Thought: Use the assigned tool.\nAction: {self.action}\nAction Input: {json.dumps(self.payload)}"


def delegate(args, invoke):
    cfg = yaml.safe_load((ROOT / "config/agents.yaml").read_text())
    key = "data_scientist_agent" if args["operation"] == "mean" else "data_analyst_agent"
    target = cfg[key]["role"]
    receipt = {}

    def specialist(role):
        @tool("query_data")
        def query_data(operation: str, column: str = "", group: str = "") -> str:
            """Execute the approved aggregate through the discovered MCP tool."""
            supplied = dict(operation=operation, column=column, group=group)
            if role != target or supplied != args:
                raise ValueError("Unexpected delegation")
            receipt.update(agent=role, output=invoke(supplied))
            return "Verified result captured." if "error" not in receipt["output"] else "Query declined."
        return query_data

    def agent(name):
        row = cfg[name]
        manager = name == "supervisor_agent"
        action = "Delegate work to coworker" if manager else "query_data"
        payload = dict(coworker=target, task="Run the approved aggregate", context=json.dumps(args)) if manager else args
        return Agent(role=row["role"], goal=row["goal"], backstory=row["backstory"],
                     llm=ToolPolicy(model="local-policy", action=action, payload=payload),
                     allow_delegation=manager, max_iter=3, max_retry_limit=0, verbose=False,
                     tools=[] if manager else [specialist(row["role"])])

    crew = Crew(agents=[agent("data_analyst_agent"), agent("data_scientist_agent")],
                manager_agent=agent("supervisor_agent"), process=Process.hierarchical,
                tasks=[Task(description="Delegate this approved request " + json.dumps(args),
                            expected_output="A tool receipt")], cache=False, verbose=False)
    crew.kickoff()
    if "output" not in receipt:
        raise RuntimeError("No specialist receipt. No answer available.")
    return receipt


async def run(text, question=None, ollama=False):
    if len(text.encode()) > 1_048_576:
        raise ValueError("Upload up to 1 MB")
    log = []
    params = StdioServerParameters(command=sys.executable, args=["-m", "mcp_server.server"], cwd=str(ROOT))
    async with asyncio.timeout(95), stdio_client(params) as pipes, ClientSession(*pipes) as client:
        await client.initialize()
        names = sorted(t.name for t in (await client.list_tools()).tools)
        if names != ["profile_csv", "query_data"]:
            raise RuntimeError("Unexpected tool catalog")
        log.append(dict(stage="discover", tools=names))

        async def call(name, payload):
            start = time.monotonic()
            result = await client.call_tool(name, payload)
            data = result.structuredContent
            if result.isError or not isinstance(data, dict):
                raise RuntimeError("MCP call failed")
            log.append(dict(stage="tool", tool=name, ms=round(1000*(time.monotonic()-start)),
                            ok="error" not in data))
            return data

        schema = await call("profile_csv", {"text": text})
        report = dict(source=hashlib.sha256(text.encode()).hexdigest(), profile=schema, events=log)
        if "error" in schema:
            report["error"] = schema["error"]
        elif question is not None:
            try:
                args = await asyncio.to_thread(plan, question, schema["columns"], ollama)
                log.append(dict(stage="plan", policy="Ollama + rule agreement" if ollama else "rules", **args))
                loop = asyncio.get_running_loop()

                def invoke(params):
                    return asyncio.run_coroutine_threadsafe(call("query_data", params), loop).result(15)

                receipt = await asyncio.to_thread(delegate, args, invoke)
                log.append(dict(stage="receipt", agent=receipt["agent"]))
                report.update(receipt["output"])
            except ValueError as exc:
                report["error"] = str(exc)
    return report
