import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import engine
import main


class Checks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.c, specs = engine.validate(
            {**main.DEFAULT, "cwd": tmp.name, "key": "sk-ant-test-local"}
        )
        self.events = []
        self.h = engine.Hub(
            self.c, specs, lambda *a: self.events.append(a), lambda _: None
        )
        self.parent = self.h.nodes["parent"]
        self.parent.available = self.h.ready = True

    def test_old_settings_do_not_override_session(self):
        path = Path(self.c["cwd"]) / "settings.json"
        legacy = {"workspace": "wrkspc_123", "model": "Opus", "children": "helper|new"}
        with patch.object(main, "CONFIG", path):
            path.write_text(json.dumps(legacy))
            bridge = main.Bridge()
            migrated = bridge.defaults()
            self.assertEqual(migrated["model"], "")
            self.assertFalse(migrated["overrideWorkspace"])
            self.assertEqual(migrated["childMode"], "custom")
            main.store({**migrated, **legacy})
            self.assertEqual(bridge.defaults()["model"], "")

    def test_child_modes(self):
        self.assertEqual(list(self.h.nodes), ["parent", "review", "tests"])
        for mode, expected in [("off", ["parent"]), ("custom", ["parent", "helper"])]:
            _, specs = engine.validate(dict(self.c, childMode=mode, children="helper|new"))
            self.assertEqual(list(specs), expected)

    def test_session_model(self):
        folder = self.c["cwd"]
        sid = self.parent.new_id
        path = Path(folder, "projects", engine.sdk.project_key_for_directory(folder), sid + ".jsonl")
        path.parent.mkdir(parents=True)
        records = [
            {"type": "assistant", "message": {"model": "previous"}},
            {"type": "assistant", "message": {"model": "claude-opus-5-6"}},
            {"type": "assistant", "isSidechain": True, "message": {"model": "other"}},
            {"type": "assistant", "isApiErrorMessage": True, "message": {"model": "bad"}},
            {"type": "assistant", "message": {"model": "<synthetic>"}},
        ]
        path.write_text("\n".join(map(json.dumps, records)) + "\n{")
        with patch.dict("os.environ", CLAUDE_CONFIG_DIR=folder):
            self.assertEqual(engine.session_model(sid, folder), "claude-opus-5-6")
            specs = {"parent": (sid, folder), "review": ("", folder)}
            hub = engine.Hub(self.c, specs, None, None)
            for node in hub.nodes.values():
                self.assertEqual(node.options().model, "claude-opus-5-6")
            self.c["model"] = "explicit"
            self.assertEqual(engine.Hub(self.c, specs, None, None).nodes["parent"].model, "explicit")

    def test_history_search(self):
        folder, sid = self.c["cwd"], self.parent.new_id
        with patch.dict("os.environ", CLAUDE_CONFIG_DIR=folder):
            path = engine.transcript_path(sid, folder)
            path.parent.mkdir(parents=True)
            rows = [
                {"type": "user", "message": {"content": "Straße in Berlin"}},
                {"type": "assistant", "uuid": "reply", "message": {"content": [
                    {"type": "thinking", "thinking": "hidden"},
                    {"type": "text", "text": "Berlin details"}]}},
                {"type": "user", "isSidechain": True, "message": {"content": "hidden"}},
                {"type": "user", "message": {"content": "x" * 270000}},
            ] + [{"type": "user", "message": {"content": str(i)}} for i in range(40)]
            path.write_text("\n".join(map(json.dumps, rows)) + "\n{")
            self.assertEqual(len(list(engine.preview(sid, folder))), 30)
            hits = list(engine.search_history(folder, "BERLIN", sid))
            self.assertEqual([hit["body"] for hit in hits], ["Berlin details", "Straße in Berlin"])
            self.assertFalse(list(engine.search_history(folder, "hidden", sid)))
            self.assertFalse(list(engine.search_history(folder, "", sid, lambda: True)))
            sessions = [engine.sdk.SDKSessionInfo(self.parent.new_id, "Coding", 0)]
            with patch.object(engine.sdk, "list_sessions", return_value=sessions):
                for term in ("CODING", sid[:9], "strasse"):
                    self.assertEqual(next(engine.search_history(folder, term))["id"], sid)

    def test_desktop_handoff(self):
        folder, sid = self.c["cwd"], self.parent.new_id
        with patch.dict("os.environ", CLAUDE_CONFIG_DIR=folder,
                        ANTHROPIC_API_KEY="sk-ant-test-local"), patch("main.subprocess.Popen") as launch:
            path = engine.transcript_path(sid, folder)
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"type": "assistant", "uuid": "ok", "message": {}}))
            self.assertTrue(engine.saved_reply(sid, folder, "ok"))
            self.assertFalse(engine.saved_reply(sid, folder, "unwritten"))
            bridge = main.Bridge()
            bridge.desktop(folder, "bad id")
            launch.assert_not_called()
            launch.return_value.wait.return_value = 0
            bridge.desktop(folder, sid)
            self.assertEqual(launch.call_args.args[0], ["claude", "--desktop", "--resume", sid])
            self.assertEqual(launch.call_args.kwargs["cwd"], Path(folder))
            self.assertNotIn("ANTHROPIC_API_KEY", launch.call_args.kwargs["env"])

    def test_launcher_environment(self):
        with patch.dict("os.environ", ANTHROPIC_API_KEY="sk-ant-test-local",
                        ANTHROPIC_CUSTOM_HEADERS="x-test: OK"):
            c, specs = engine.validate(dict(self.c, key="", workspace="wrkspc_123"))
            opts = engine.Hub(c, specs, None, None).nodes["parent"].options()
            self.assertIsNone(opts.model)
            self.assertNotIn("ANTHROPIC_CUSTOM_HEADERS", opts.env)
            self.assertNotIn("ANTHROPIC_BASE_URL", opts.env)
            c["overrideWorkspace"] = True
            opts = engine.Hub(c, specs, None, None).nodes["parent"].options()
            self.assertEqual(opts.env["ANTHROPIC_CUSTOM_HEADERS"],
                             "x-test: OK\nanthropic-workspace-id: wrkspc_123")

    def test_scoped_key(self):
        opts = self.parent.options()
        self.assertEqual(opts.env["ANTHROPIC_CUSTOM_HEADERS"], "")
        self.assertEqual(opts.permission_mode, "dontAsk")
        self.c["automatic"] = True
        self.assertEqual(self.parent.options().permission_mode, "bypassPermissions")

    def test_no_secret(self):
        path = Path(self.c["cwd"]) / "settings.json"
        with patch.object(main, "CONFIG", path):
            main.store(self.c)
        self.assertNotIn(self.c["key"], path.read_text())
        self.h.log("error", "parent", self.c["key"])
        self.assertNotIn(self.c["key"], str(self.events))

    def test_no_duplicate_wake(self):
        self.h.deadline = 1
        self.parent.busy = True
        self.h.tick()
        self.assertFalse(self.parent.queue)
        self.parent.busy = False
        self.h.tick()
        self.h.tick()
        self.assertEqual(len(self.parent.queue), 1)
        self.h.pause("error")
        self.assertFalse(self.parent.queue)
        self.assertIsNone(self.h.deadline)

    def test_bad_inputs(self):
        for field, value in [
            ("workspace", "wrkspc_123\nx-test: a"),
            ("budget", "nan"),
            ("children", "parent|new"),
            ("children", "tester|new\ntester|new"),
        ]:
            with self.assertRaises(ValueError):
                engine.validate({**self.c, "childMode": "custom", "children": "review|new",
                                 "overrideWorkspace": field == "workspace", field: value})
