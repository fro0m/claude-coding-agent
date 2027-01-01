"""Loopback Messages API fixture. Use dummy credentials and an isolated HOME only."""

import argparse
import json
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlsplit
from uuid import uuid4


def response(request):
    """Return a minimal ordinary answer, or one deterministic relay invocation."""
    messages = request.get("messages") or [{}]
    last = next(
        (m.get("content", []) for m in reversed(messages) if m.get("role") == "user"),
        [],
    )
    if isinstance(last, str):
        last = [{"type": "text", "text": last}]
    requested = any(
        block.get("text", "").strip().startswith("DELEGATE") for block in last
    )
    tool_result = any(block.get("type") == "tool_result" for block in last)
    tools = {tool.get("name") for tool in request.get("tools", [])}
    relay = "mcp__relay__message"
    if requested and not tool_result and relay in tools:
        block = {
            "type": "tool_use",
            "id": "toolu_" + uuid4().hex,
            "name": relay,
            "input": {"target": "review", "text": "Reply OK"},
        }
        reason = "tool_use"
    else:
        block, reason = {"type": "text", "text": "OK"}, "end_turn"
    return {
        "type": "message",
        "role": "assistant",
        "id": "msg_" + uuid4().hex,
        "model": request["model"],
        "content": [block],
        "stop_reason": reason,
        "stop_sequence": None,
        "usage": {
            "input_tokens": 12,
            "output_tokens": 4,
            "cache_read_input_tokens": 0,
            "cache_creation_input_tokens": 0,
        },
    }


def events(message):
    block = message["content"][0]
    yield {
        "type": "message_start",
        "message": {
            **message,
            "content": [],
            "stop_reason": None,
            "usage": {**message["usage"], "output_tokens": 0},
        },
    }
    if block["type"] == "tool_use":
        start = {**block, "input": {}}
        delta = {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}
    else:
        start = {"type": "text", "text": ""}
        delta = {"type": "text_delta", "text": block["text"]}
    yield {"type": "content_block_start", "index": 0, "content_block": start}
    yield {"type": "content_block_delta", "index": 0, "delta": delta}
    yield {"type": "content_block_stop", "index": 0}
    yield {
        "type": "message_delta",
        "delta": {"stop_reason": message["stop_reason"], "stop_sequence": None},
        "usage": {"output_tokens": 4},
    }
    yield {"type": "message_stop"}


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Keep secrets, paths, messages and tool input out of logs.

    def send_json(self, value, status=200):
        body = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        model = urlsplit(self.path).path.rsplit("/", 1)[-1]
        self.send_json(
            {"data": [], "has_more": False}
            if model == "models"
            else {"type": "model", "id": model, "display_name": "Fixture"}
        )

    def do_POST(self):
        path = urlsplit(self.path).path
        if path.endswith("/count_tokens"):
            return self.send_json({"input_tokens": 12})
        if not path.endswith("/messages"):
            return self.send_json({})
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 32 * 1024 * 1024:
                raise ValueError()
            request = json.loads(self.rfile.read(size))
        except ValueError:
            return self.send_json({"error": "malformed fixture request"}, 400)
        if (
            (self.server.expected_model and request.get("model") != self.server.expected_model)
            or self.headers.get("x-api-key") != "sk-ant-test-local"
            or self.headers.get("anthropic-workspace-id") != self.server.expected_workspace
        ):
            return self.send_json(
                {"error": "unexpected model, credentials or workspace"}, 400
            )
        message = response(request)
        if not request.get("stream"):
            return self.send_json(message)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        for event in events(message):
            self.wfile.write(
                f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode()
            )
            self.wfile.flush()


@contextmanager
def serve(port=0, *, expected_workspace="wrkspc_123", expected_model=None):
    """Yield the local URL of a background fixture server, then stop and close it."""
    with ThreadingHTTPServer(("127.0.0.1", port), Fixture) as server:
        server.expected_workspace = expected_workspace
        server.expected_model = expected_model
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8999)
    with serve(parser.parse_args().port) as url:
        print(url, flush=True)
        try:
            from threading import Event

            Event().wait()
        except KeyboardInterrupt:
            pass
