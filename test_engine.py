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
