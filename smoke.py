"""Integration test. No account, real workspace or external API required."""

import asyncio
import os
import tempfile
from unittest.mock import patch

import engine as e
from fake_api import serve


async def test(root, url, resume_url):
    out = []

    def emit(*a):
        print(*a, flush=True)
        out.append(a)

    def local(options):
        options.env.update(ANTHROPIC_BASE_URL=url, ENABLE_TOOL_SEARCH="false")
        return e.sdk.ClaudeSDKClient(options=options)

    c, s = e.validate(
        {
            "cwd": root,
            "key": "sk-ant-test-local",
            "sid": "",
            "children": "",
            "budget": 10,
            "interval": 2,
            "prompt": "WATCH",
            "model": "claude-opus-5-6",
            "workspace": "wrkspc_123",
            "automatic": False,
        }
    )
    h = e.Hub(c, s, emit, lambda _: None, local)

    async def until(f):
        async with asyncio.timeout(35):
            while not f():
                if h.quit.is_set():
                    raise AssertionError("Disconnected")
                await asyncio.sleep(0.1)

    task = asyncio.create_task(h.run())
    try:
        await until(lambda: h.ready)
        h.send("parent", "DELEGATE")
        await until(lambda: out.count(("busy", "parent", "Idle")) >= 2)
        assert ("assistant", "review", "OK") in out
        assert h.nodes["tests"].client is None
        h.wake(True)
        h.deadline = 1
        await until(lambda: out.count(("busy", "parent", "Idle")) >= 3)
        h.wake(False)
        sid = h.nodes["parent"].sid
    finally:
        h.quit.set()
        await task
    path = e.transcript_path(sid, root)
    before = path.stat().st_size
    assert any(hit["id"] == sid for hit in e.search_history(root, "delegate"))
    assert ("saved", "parent", "Saved locally") in out
    assert ("saved", "review", "Saved locally") in out
    print("Testing resume", sid)
    url = resume_url
    c, s = e.validate(dict(c, sid=sid, childMode="off", model="", key="", overrideWorkspace=False))
    assert e.session_model(sid, root) == "claude-opus-5-6"
    h = e.Hub(c, s, emit, lambda _: None, local)
    task = asyncio.create_task(h.run())
    try:
        await until(lambda: h.ready)
        count = out.count(("busy", "parent", "Idle"))
        h.send("parent", "CHECK")
        await until(lambda: out.count(("busy", "parent", "Idle")) > count)
        assert h.nodes["parent"].sid == sid and not any(a[0] == "error" for a in out)
    finally:
        h.quit.set()
        await task
    assert path.stat().st_size > before
    restored = e.sdk.get_session_messages(sid, directory=root)
    assert "DELEGATE" in str(restored[0].message)
    assert "Linked children" not in str(restored[0].message)
    assert "CHECK" in str(restored[-2].message)
    assert restored[-1].type == "assistant" and "OK" in str(restored[-1].message)
    assert any(hit["body"] == "CHECK" for hit in e.search_history(root, "check", sid))
    print("PASS")


if __name__ == "__main__":
    with (
        tempfile.TemporaryDirectory() as root,
        serve(expected_model="claude-opus-5-6") as url,
        serve(expected_workspace=None, expected_model="claude-opus-5-6") as resume_url,
    ):
        env = {
            "HOME": root,
            "ANTHROPIC_API_KEY": "sk-ant-test-local",
            "PATH": os.environ["PATH"],
            "NO_PROXY": "127.0.0.1,localhost",
            "HTTPS_PROXY": "http://127.0.0.1:1",
            "HTTP_PROXY": "http://127.0.0.1:1",
            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        }
        with patch.dict(os.environ, env, clear=True):
            asyncio.run(test(root, url, resume_url))
