from mcp_server.engine import profile, read
import json
from crewai.tools import tool

@tool("Profile DataFrame")
def profile_dataframe(text: str) -> str:
    """Profile bounded CSV contents."""
    return json.dumps(profile(read(text)))


@tool("Suggest KPI Metrics")
def suggest_kpi_metrics(domain: str) -> str:
    """Suggest KPIs based on dataset columns and business domain."""
    kpis = {
        "ecommerce": ["Total revenue", "Average order value", "Repeat purchase rate", "Order cancellation rate", "Monthly active customers"],
        "finance": ["Net Profit Margin", "Gross Margin", "Operating Cash Flow"],
        "saas": ["Monthly Recurring Revenue (MRR)", "Churn Rate", "Customer Acquisition Cost (CAC)"]
    }
    return json.dumps({"recommended_kpis": kpis.get(domain.lower(), ["Total Users", "Active Sessions", "Conversion Rate"])})

@tool("Generate Dashboard Layout")
def generate_dashboard_layout(dashboard_name: str) -> str:
    """Suggest a dashboard structure."""
    return json.dumps({
        "dashboard_name": dashboard_name,
        "sections": ["Revenue Overview", "Customer Segments", "Product Performance", "Churn Indicators"]
    })

@tool("Validate SQL Safety")
def validate_sql_safety(query: str) -> str:
    """Raw SQL is deliberately unsupported. Use a structured aggregate."""
    return json.dumps({"safe": False, "reason": "Choose an aggregate and columns instead."})
