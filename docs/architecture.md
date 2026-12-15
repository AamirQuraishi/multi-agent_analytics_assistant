# A single analysis request

```mermaid
flowchart TD
    UI[Streamlit] --> Client[Private stdio client]
    Client -->|discover and profile| MCP[FastMCP child]
    UI --> Plan[Rules or loopback Ollama]
    Plan -->|validated aggregate| Manager[CrewAI supervisor]
    Manager -->|count, sum, min, max| Analyst[Analyst]
    Manager -->|mean| Scientist[Scientist]
    Analyst -->|query_data| Client
    Scientist -->|query_data| Client
    MCP --> Frame[Pandas in memory]
    Frame --> DB[DuckDB aggregate]
    DB --> Receipt[SQL, rows and events]
    Receipt --> UI
```

The asynchronous session stays on one loop. CrewAI runs in a worker thread. The specialist submits a coroutine to that loop, verifies role and arguments and captures the MCP response. Every request gets a fresh server. No shared uploaded table or generated narrative. The original chat and advisory YAML tasks remain separate.
