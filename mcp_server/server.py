"""One in-memory dataset per child process. The client sends CSV bytes as UTF-8 text."""
from typing import Any
import csv
from mcp.server.fastmcp import FastMCP
from mcp_server.engine import aggregate, profile, read

mcp = FastMCP("csv_analytics", log_level="WARNING")
_frame = None


@mcp.tool()
def profile_csv(text: str) -> dict[str, Any]:
    """Load and profile one bounded CSV document, without accepting file paths."""
    global _frame
    _frame = None
    try:
        _frame = read(text)
        return profile(_frame)
    except (ValueError, csv.Error):
        return {"error": "Invalid CSV. Check headers, row widths and size limits."}


@mcp.tool()
def query_data(operation: str, column: str = "", group: str = "") -> dict[str, Any]:
    """Count rows or compute mean, sum, min or max on a numeric column, optionally grouped."""
    if _frame is None:
        return {"error": "Load a CSV first."}
    try:
        return aggregate(_frame, operation, column, group)
    except ValueError as exc:
        return {"error": str(exc)}


if __name__ == "__main__":
    mcp.run(transport="stdio")
