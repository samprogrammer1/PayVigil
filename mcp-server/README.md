# PayMind AI MCP Server

Model Context Protocol (MCP) server exposing **read-only**, permission-checked, and audit-logged PayMind tools to compatible AI clients.

## Available Tools

- `search_transactions`
- `get_transaction_details`
- `get_payment_events`
- `get_webhook_history`
- `get_transaction_logs`
- `search_payment_runbooks`
- `investigate_transaction`
- `get_reconciliation_summary`
- `get_reconciliation_exceptions`

## Configuration Example (stdio)

```json
{
  "mcpServers": {
    "paymind": {
      "command": "/path/to/PayMind-AI/backend/.venv/bin/python",
      "args": ["/path/to/PayMind-AI/mcp-server/server.py"],
      "env": {
        "PAYMIND_API_KEY": "pm_live_your_api_key_here",
        "DATABASE_URL": "postgresql+psycopg2://paymind:paymind_dev_password@localhost:5432/paymind",
        "QDRANT_URL": "http://localhost:6333"
      }
    }
  }
}
```
