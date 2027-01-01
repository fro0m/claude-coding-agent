"""Qt bridge. Only the worker thread touches the asyncio SDK clients."""

import asyncio
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import keyring
from PySide6.QtCore import QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from engine import Hub, ident, search_history, transcript_path, validate

CONFIG = Path.home() / ".config/claude-coding-agent/settings.json"
SERVICE = "claude-coding-agent"
FIELDS = (
    "cwd",
    "sid",
    "children",
    "childMode",
    "workspace",
    "overrideWorkspace",
    "interval",
    "budget",
    "prompt",
)
DEFAULT = {
    "cwd": str(Path.home()),
    "sid": "",
    "workspace": "",
    "model": "",
    "overrideWorkspace": False,
    "interval": 15,
    "budget": 10,
    "children": "",
    "childMode": "auto",
    "automatic": False,
    "prompt": "Check the status of outstanding work and background jobs. Verify results. "
    "Report changes and blockers. Do not deploy, send messages externally or repeat completed actions.",
}


def store(config):
    CONFIG.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp = CONFIG.with_suffix(f".{os.getpid()}.tmp")
    with temp.open("w") as f:
        json.dump({k: config[k] for k in FIELDS}, f, indent=2)
    temp.replace(CONFIG)


def vault():
    backend = keyring.get_keyring()
    for candidate in getattr(backend, "backends", [backend]):
        if type(candidate).__module__ in (
            "keyring.backends.SecretService",
            "keyring.backends.kwallet",
        ):
            return candidate
    raise RuntimeError("Unlock KWallet or Secret Service, or use a temporary key.")


class Bridge(QObject):
    update = Signal(str, str, str)
    found = Signal(int, "QVariantMap")
    finished = Signal(int, str)

    def __init__(self):
        super().__init__()
        self.thread = self.hub = self.loop = None
        self.stopping = threading.Event()
        self.cancel_search = threading.Event()

    @Slot(result="QVariantMap")
    def defaults(self):
        values = DEFAULT.copy()
        if CONFIG.exists():
            try:
                raw = json.loads(CONFIG.read_text())
                values.update({k: raw[k] for k in FIELDS if k in raw})
                if "childMode" not in raw and values["children"].strip():
                    values["childMode"] = "custom"
            except (ValueError, OSError, TypeError):
                pass
        return values

    def error(self, text):
        self.update.emit("error", "parent", str(text))

    @Slot()
    def cancelSearch(self):
        self.cancel_search.set()

    @Slot(str, str, str, int)
    def search(self, folder, query, sid, generation):
        self.cancelSearch()
        cancel = self.cancel_search = threading.Event()

        def run():
            status = ""
            try:
                hits = search_history(folder, query, sid, cancel.is_set)
                for index, hit in enumerate(hits):
                    if cancel.is_set():
                        return
                    if index == 250:
                        status = "Showing 250 results. Refine your search for more."
                        break
                    self.found.emit(generation, hit)
            except Exception as exc:
                status = str(exc)
            if not cancel.is_set():
                self.finished.emit(generation, status)

        threading.Thread(target=run, daemon=True).start()

    @Slot(str, str)
    def desktop(self, folder, sid):
        if self.thread and self.thread.is_alive():
            self.error("Disconnect before opening Claude Desktop.")
            return
        try:
            sid = ident(sid)
            cwd = Path(folder).expanduser().resolve()
            if not sid or not transcript_path(sid, cwd).is_file():
                raise ValueError("No local session found in that project.")
            env = {k: v for k, v in os.environ.items()
                   if not k.startswith("ANTHROPIC_") and k != "CLAUDE_CODE_OAUTH_TOKEN"}
            process = subprocess.Popen(
                ["claude", "--desktop", "--resume", sid], cwd=cwd, env=env,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except (OSError, ValueError) as exc:
            self.error(f"Could not launch Claude Desktop. {exc}")
            return

        def monitor():
            if process.wait():
                self.error("Desktop handoff failed. Check the Claude CLI, Desktop and subscription sign-in.")
        threading.Thread(target=monitor, daemon=True).start()

    @Slot(result=str)
    def cachedKey(self):
        try:
            key = vault().get_password(SERVICE, "developer")
            if not key:
                self.error("No saved key.")
            return key or ""
        except Exception:
            self.error("Keyring unavailable. Unlock KWallet or Secret Service.")
            return ""

    @Slot()
    def forgetKey(self):
        try:
            vault().delete_password(SERVICE, "developer")
            self.update.emit("log", "parent", "Removed the saved key from the keyring.")
        except Exception:
            self.error("Could not remove saved key. Check your desktop keyring.")

    @Slot("QVariantMap")
    def start(self, config):
        if self.thread and self.thread.is_alive():
            return
        self.stopping.clear()
        self.update.emit("state", "parent", "starting")
        self.thread = threading.Thread(target=self.worker, args=(config,), daemon=True)
        self.thread.start()

    def worker(self, raw):
        async def main():
            c, specs = validate(raw)
            store(c)
            if c.get("remember"):
                try:
                    vault().set_password(SERVICE, "developer", c["key"])
                except Exception:
                    self.error("Keyring unavailable. Using key in memory only.")

            def save(ids):
                c["sid"] = ids.get("parent", "")
                if c["childMode"] != "custom":
                    store(c)
                    return
                c["children"] = "\n".join(
                    f"{k}|{ids.get(k) or 'new'}"
                    + ("|" + folder if folder != c["cwd"] else "")
                    for k, (_, folder) in specs.items()
                    if k != "parent"
                )
                self.update.emit("children", "parent", c["children"])
                store(c)

            self.loop = asyncio.get_running_loop()
            self.hub = Hub(c, specs, self.update.emit, save)
            model = self.hub.nodes["parent"].model or "SDK default"
            self.update.emit("model", "parent", model)
            source = "environment" if c["from_env"] else "key field"
            workspace = "explicit workspace" if c["overrideWorkspace"] else "no workspace override"
            self.update.emit("log", "parent", f"{model} • {source} • {workspace}")
            if not self.stopping.is_set():
                await self.hub.run()

        try:
            asyncio.run(main())
        except Exception as exc:
            self.error(
                str(exc).replace(
                    raw.get("key") or os.getenv("ANTHROPIC_API_KEY") or "\0",
                    "[redacted]",
                )
            )
        finally:
            self.hub = self.loop = None
            self.update.emit("state", "parent", "offline")

    def post(self, func):
        hub, loop = self.hub, self.loop
        if hub and loop and not loop.is_closed():
            try:
                loop.call_soon_threadsafe(func, hub)
            except RuntimeError:
                pass

    @Slot()
    def stop(self):
        self.stopping.set()
        self.post(lambda h: h.quit.set())

    @Slot(str, str)
    def send(self, target, text):
        self.post(lambda h: h.send(target, text))

    @Slot(str)
    def interrupt(self, target):
        self.post(lambda h: asyncio.create_task(h.interrupt(target)))

    @Slot(bool)
    def wake(self, enabled):
        self.post(lambda h: h.wake(enabled))

    def close(self):
        self.cancelSearch()
        self.stop()
        if self.thread:
            self.thread.join(15)


def launch():
    os.umask(0o077)
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Fusion")
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Claude Coding Agent")
    bridge = Bridge()
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("bridge", bridge)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name("Main.qml").resolve())))
    if not engine.rootObjects():
        return 1
    app.aboutToQuit.connect(bridge.close)
    if "--check-ui" in sys.argv:

        def inspect():
            bridge.update.emit("targets", "parent", '["parent","review"]')
            bridge.update.emit("state", "parent", "online")
            bridge.update.emit(
                "assistant", "review", "Connected to Qt • offline interface test"
            )
            bridge.update.emit("partial", "parent", "Streaming preview")
            QTimer.singleShot(300, app.quit)

        QTimer.singleShot(200, inspect)
    return app.exec()


if __name__ == "__main__":
    sys.exit(launch())
