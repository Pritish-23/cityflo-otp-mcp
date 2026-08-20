"""A real stdio JSON-RPC client exercising the MCP server end-to-end."""
from __future__ import annotations

import json
import subprocess
import sys


def send(process: subprocess.Popen[str], request: dict) -> dict:
    process.stdin.write(json.dumps(request) + "\n")
    process.stdin.flush()
    return json.loads(process.stdout.readline())


def main() -> None:
    process = subprocess.Popen([sys.executable, "-m", "cityflo_otp.server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "demo", "version": "0.1"}}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "get_route_lateness", "arguments": {"route_id": "R-12", "start_date": "2026-06-15", "end_date": "2026-06-19"}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "list_late_trips", "arguments": {"route_id": "R-12", "start_date": "2026-06-15", "end_date": "2026-06-19"}}},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "get_data_quality_report", "arguments": {"route_id": "R-12"}}},
        ]
        for request in requests:
            print(json.dumps(send(process, request), indent=2))
    finally:
        process.terminate()


if __name__ == "__main__":
    main()
