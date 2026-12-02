"""Paper Desktop MCP tools over its documented loopback transport."""

import json
import urllib.request


class Desktop:
    def __init__(self):
        self.headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        self.seq = 0
        self.rpc(
            "initialize",
            {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "poke-paper-experiment", "version": "1"},
            },
        )
        self.rpc("notifications/initialized", None)

    def rpc(self, method, params):
        body = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            self.seq += 1
            body.update(id=self.seq, params=params)
        req = urllib.request.Request(
            "http://127.0.0.1:29979/mcp", json.dumps(body).encode(), self.headers
        )
        with urllib.request.urlopen(req, timeout=180) as res:
            if res.headers.get("mcp-session-id"):
                self.headers["mcp-session-id"] = res.headers["mcp-session-id"]
            data = res.read().decode()
        if not data.strip():
            return {}
        if data.startswith("event:"):
            data = next(
                line[6:] for line in data.splitlines() if line.startswith("data: ")
            )
        result = json.loads(data)
        if result is None:
            return {}
        if "error" in result:
            raise RuntimeError(result["error"])
        return result["result"]

    def call(self, tool_name, **params):
        raw = self.rpc("tools/call", {"name": tool_name, "arguments": params})
        if raw.get("isError"):
            raise RuntimeError(raw)
        return raw
