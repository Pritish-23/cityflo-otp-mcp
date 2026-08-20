from __future__ import annotations

"""Minimal dependency-free MCP stdio server for the take-home.

It implements the JSON-RPC methods a client needs for initialization, tool
discovery, and deterministic tool calls. Transport is deliberately separated
from the analysis code so the metrics remain easy to test.
"""

import json
import sys
from pathlib import Path
from typing import Any

from .analysis import TripStore


ROOT = Path(__file__).resolve().parents[2]
STORE = TripStore(ROOT / "data" / "trips.csv")

TOOLS = [
    {"name": "get_route_lateness", "description": "Compute audited arrival-lateness metrics for one route. Use before writing a narrative answer.",
     "inputSchema": {"type": "object", "properties": {"route_id": {"type": "string"}, "start_date": {"type": "string"}, "end_date": {"type": "string"}, "late_threshold_minutes": {"type": "integer", "minimum": 0}}, "required": ["route_id"]}},
    {"name": "list_late_trips", "description": "Return the individual late trips behind a route metric so an ops lead can audit it.",
     "inputSchema": {"type": "object", "properties": {"route_id": {"type": "string"}, "start_date": {"type": "string"}, "end_date": {"type": "string"}, "late_threshold_minutes": {"type": "integer", "minimum": 0}}, "required": ["route_id"]}},
    {"name": "get_data_quality_report", "description": "Show rows quarantined or deduplicated before metrics were computed.",
     "inputSchema": {"type": "object", "properties": {"route_id": {"type": "string"}, "start_date": {"type": "string"}, "end_date": {"type": "string"}}}},
]


def call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "get_route_lateness":
        return STORE.route_lateness(**arguments)
    if name == "list_late_trips":
        return STORE.late_trips(**arguments)
    if name == "get_data_quality_report":
        return STORE.quality_report(**arguments)
    raise ValueError(f"unknown tool: {name}")


def reply(request: dict[str, Any]) -> dict[str, Any] | None:
    method, request_id = request.get("method"), request.get("id")
    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"protocolVersion": "2024-11-05", "serverInfo": {"name": "cityflo-otp", "version": "0.1.0"}, "capabilities": {"tools": {}}}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        try:
            payload = call_tool(request["params"]["name"], request["params"].get("arguments", {}))
            return {"jsonrpc": "2.0", "id": request_id, "result": {"content": [{"type": "text", "text": json.dumps(payload, sort_keys=True)}], "structuredContent": payload}}
        except (KeyError, TypeError, ValueError) as error:
            return {"jsonrpc": "2.0", "id": request_id, "result": {"isError": True, "content": [{"type": "text", "text": str(error)}]}}
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": f"method not found: {method}"}}


def main() -> None:
    for line in sys.stdin:
        try:
            response = reply(json.loads(line))
            if response is not None:
                print(json.dumps(response), flush=True)
        except json.JSONDecodeError:
            print(json.dumps({"jsonrpc": "2.0", "error": {"code": -32700, "message": "invalid JSON"}}), flush=True)


if __name__ == "__main__":
    main()
