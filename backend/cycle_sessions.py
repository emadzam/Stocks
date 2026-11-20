"""Serialized sessions, model-call admission, and immutable assessment deliveries."""
import asyncio
import json
import os
import time
import uuid
from dataclasses import dataclass

from agents import RunConfig
from agents.models.interface import Model, ModelProvider
from agents.models.openai_provider import OpenAIProvider
from openai import AsyncOpenAI
from pydantic import BaseModel, Field

from .review_agent import error_result
from .scan_agents import ScanOptions


class SessionOptions(BaseModel):
    interval_seconds: float = Field(default=60, ge=0.01, le=86400, allow_inf_nan=False)
    maximum_cycles: int = Field(default=5, ge=1, le=100, strict=True)
    call_limit: int = Field(default=20, ge=1, le=1000, strict=True)
    candidate_limit: int = Field(default=3, ge=1, le=5, strict=True)


class WorkStopped(RuntimeError):
    pass


class CountedModel(Model):
    def __init__(self, inner, control, role, capture_id):
        self.inner, self.control = inner, control
        self.role, self.capture_id = role, capture_id

    async def get_response(self, *args, **kwargs):
        return await self.control.call(
            self.role, lambda: self.inner.get_response(*args, **kwargs), self.capture_id)

    async def stream_response(self, *args, **kwargs):
        raise WorkStopped("Session execution uses non-streaming model requests.")
        yield  # Satisfy the SDK's asynchronous iterator interface.

    async def _cleanup_on_run_end(self, owner):
        await self.inner._cleanup_on_run_end(owner)


class CountedProvider(ModelProvider):
    def __init__(self, provider, control, role, capture_id):
        self.provider, self.control = provider, control
        self.role, self.capture_id = role, capture_id

    def get_model(self, name):
        return CountedModel(self.provider.get_model(name), self.control, self.role, self.capture_id)


@dataclass
class CycleControl:
    manager: object
    session_id: str
    cycle: int
    client: object
    deadline: float
    capture_id: str | None = None

    def check(self, needs_call=False):
        state = self.manager.state(self.session_id)
        if state["stop_requested"] or time.monotonic() > self.deadline:
            raise WorkStopped("Session stopped or agent-run deadline reached.")
        if needs_call and state["calls_started"] >= state["options"]["call_limit"]:
            raise WorkStopped("Session call limit reached.")

    def config(self, role, capture_id=None):
        self.deadline = time.monotonic() + 90
        provider = OpenAIProvider(openai_client=self.client)
        return RunConfig(tracing_disabled=True,
                         model_provider=CountedProvider(provider, self, role, capture_id))

    async def call(self, role, operation, capture_id=None):
        self.check(needs_call=True)
        state = self.manager.state(self.session_id)
        state["calls_started"] += 1
        self.manager.save(state)
        request_id = str(uuid.uuid4())
        self.manager.log(self.session_id, self.cycle, "call_started", capture_id,
                         {"request_id": request_id, "role": role, "number": state["calls_started"]})
        try:
            value = await operation()
        except BaseException as exc:
            self.manager.log(self.session_id, self.cycle, "failed", capture_id,
                             {"request_id": request_id, "role": role, "error": error_result(exc)})
            raise
        payload = value if isinstance(value, dict) else {
            "response_id": value.response_id,
            "output": [item.model_dump(mode="json") for item in value.output],
        }
        state = self.manager.state(self.session_id)
        late = state["stop_requested"] or time.monotonic() > self.deadline
        self.manager.log(self.session_id, self.cycle, "late" if late else "call_completed",
                         capture_id, {"request_id": request_id, "role": role, "result": payload})
        if late:
            raise WorkStopped("Response arrived after Stop or the agent-run deadline.")
        return value

    async def decision(self, operation):
        return await self.call("decision_api", operation, self.capture_id)

    def deliver(self, row, capture_id=None):
        return self.manager.deliver(self.session_id, self.cycle, capture_id, row,
                                    late=time.monotonic() > self.deadline)


class CycleSessions:
    TERMINAL = {"complete", "stopped", "limit_reached", "failed", "interrupted"}

    def __init__(self, db, runs):
        self.db, self.runs = db, runs
        self.tasks, self.wakeups = {}, {}
        db.executescript("""
            CREATE TABLE IF NOT EXISTS cycle_sessions (id TEXT PRIMARY KEY, state TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS cycle_activity (
                id INTEGER PRIMARY KEY, session_id TEXT NOT NULL, cycle INTEGER NOT NULL,
                kind TEXT NOT NULL, capture_id TEXT, at_ms INTEGER NOT NULL, payload TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS cycle_deliveries (
                session_id TEXT, cycle INTEGER, capture_id TEXT, tool TEXT,
                PRIMARY KEY(session_id, cycle, capture_id, tool)
            );
            CREATE TABLE IF NOT EXISTS cycle_assessments (
                session_id TEXT, cycle INTEGER, capture_id TEXT, result TEXT NOT NULL,
                PRIMARY KEY(session_id, cycle, capture_id)
            );
        """)
        for session_id, encoded in db.execute("SELECT id,state FROM cycle_sessions").fetchall():
            state = json.loads(encoded)
            if state["status"] not in self.TERMINAL:
                state.update(status="interrupted", stop_requested=True, reason="Backend restarted.")
                self.save(state)

    def save(self, state):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO cycle_sessions VALUES (?, ?)",
                            (state["id"], json.dumps(state)))

    def state(self, session_id):
        row = self.db.execute("SELECT state FROM cycle_sessions WHERE id=?", (session_id,)).fetchone()
        if row is None:
            raise KeyError("Session not found")
        return json.loads(row[0])

    def log(self, session_id, cycle, kind, capture_id, payload):
        with self.db:
            self.db.execute("INSERT INTO cycle_activity VALUES (NULL,?,?,?,?,?,?)",
                            (session_id, cycle, kind, capture_id, time.time_ns() // 1000000,
                             json.dumps(payload)))

    def get(self, session_id):
        state = self.state(session_id)
        state["current_run"] = self.runs.get(state["run_ids"][-1]) if state["run_ids"] else None
        state["assessments"] = [
            {"cycle": row[0], "capture_id": row[1], "result": json.loads(row[2])}
            for row in self.db.execute("SELECT cycle,capture_id,result FROM cycle_assessments WHERE session_id=? ORDER BY cycle,capture_id", (session_id,))]
        return state

    def activity(self, session_id):
        self.state(session_id)
        return [{"id": row[0], "cycle": row[1], "kind": row[2], "capture_id": row[3],
                 "at_ms": row[4], "data": json.loads(row[5])}
                for row in self.db.execute("SELECT id,cycle,kind,capture_id,at_ms,payload FROM cycle_activity WHERE session_id=? ORDER BY id", (session_id,))]

    def deliver(self, session_id, cycle, capture_id, row, late=False):
        state = self.state(session_id)
        identity = capture_id or ""
        existing = self.db.execute(
            "SELECT 1 FROM cycle_deliveries WHERE session_id=? AND cycle=? AND capture_id=? AND tool=?",
            (session_id, cycle, identity, row["tool"])).fetchone()
        if existing:
            self.log(session_id, cycle, "duplicate", capture_id, row)
            return False
        with self.db:
            self.db.execute("INSERT INTO cycle_deliveries VALUES (?,?,?,?)",
                            (session_id, cycle, identity, row["tool"]))
        if state["stop_requested"] or late:
            self.log(session_id, cycle, "late", capture_id, row)
            return False
        result = row["result"]
        kind = "failed" if result.get("ok") is False else (
            "scanner_evidence" if row["tool"] == "read_saved_watchlist" else "tool_result")
        if row["tool"] == "request_chart_assessment" and result.get("ok"):
            with self.db:
                self.db.execute("INSERT OR IGNORE INTO cycle_assessments VALUES (?,?,?,?)",
                                (session_id, cycle, capture_id, json.dumps(result)))
        self.log(session_id, cycle, kind, capture_id, row)
        return True

    def create(self, scan_id, options, once=False, launch=True):
        for encoded, in self.db.execute("SELECT state FROM cycle_sessions"):
            if json.loads(encoded)["status"] not in self.TERMINAL:
                raise ValueError("A session is still active. Wait for its in-flight work to settle.")
        self.runs.scans.get_scan(scan_id)
        if once:
            options = options.model_copy(update={"maximum_cycles": 1})
        run = self.runs.create(scan_id, ScanOptions(limit=options.candidate_limit))
        state = {"id": str(uuid.uuid4()), "scan_id": scan_id, "status": "queued",
                 "options": options.model_dump(), "calls_started": 0, "cycles_started": 0,
                 "cycles_completed": 0, "run_ids": [run["id"]], "stop_requested": False}
        self.save(state)
        if launch:
            wakeup = asyncio.Event()
            self.wakeups[state["id"]] = wakeup
            task = asyncio.create_task(self.execute(state["id"]))
            self.tasks[state["id"]] = task
            task.add_done_callback(lambda done: self.tasks.pop(state["id"], None))
        return state

    def stop(self, session_id):
        state = self.state(session_id)
        if state["status"] not in self.TERMINAL and not state["stop_requested"]:
            state.update(stop_requested=True, status="stopping", reason="User pressed Stop.")
            self.save(state)
            self.log(session_id, state["cycles_started"], "stop", None, {"reason": state["reason"]})
            if session_id in self.wakeups:
                self.wakeups[session_id].set()
        return self.get(session_id)

    async def execute(self, session_id):
        try:
            while True:
                state = self.state(session_id)
                if state["stop_requested"]:
                    state["status"] = "stopped"
                    self.save(state)
                    break
                if state["calls_started"] >= state["options"]["call_limit"]:
                    state.update(status="limit_reached", reason="Session call limit reached.")
                    self.save(state)
                    break
                if state["cycles_started"] >= state["options"]["maximum_cycles"]:
                    state.update(status="complete", reason="Maximum cycles reached.")
                    self.save(state)
                    break
                if state["cycles_started"]:
                    run = self.runs.create(state["scan_id"], ScanOptions(limit=state["options"]["candidate_limit"]))
                    state["run_ids"].append(run["id"])
                state["cycles_started"] += 1
                cycle = state["cycles_started"]
                state["status"] = "running"
                self.save(state)
                self.log(session_id, cycle, "cycle_started", None, {"run_id": state["run_ids"][-1]})
                async with AsyncOpenAI(api_key=os.environ.get("OPENAI_API_KEY") or "unconfigured",
                                       timeout=30, max_retries=0) as client:
                    control = CycleControl(self, session_id, cycle, client, float("inf"))
                    await self.runs.execute(state["run_ids"][-1], control=control)
                state = self.state(session_id)
                state["cycles_completed"] += 1
                self.save(state)
                self.log(session_id, cycle, "cycle_finished", None,
                         {"run": self.runs.get(state["run_ids"][-1])})
                if self.runs.get(state["run_ids"][-1])["status"] == "error" and not (
                    state["stop_requested"] or state["calls_started"] >= state["options"]["call_limit"]
                ):
                    state.update(status="failed", reason="Cycle failed. See activity log.")
                    self.save(state)
                    break
                if (not state["stop_requested"] and state["calls_started"] < state["options"]["call_limit"]
                        and state["cycles_started"] < state["options"]["maximum_cycles"]):
                    state["status"] = "waiting"
                    self.save(state)
                    try:
                        await asyncio.wait_for(self.wakeups.setdefault(session_id, asyncio.Event()).wait(),
                                               state["options"]["interval_seconds"])
                    except TimeoutError:
                        pass
        except Exception as exc:
            state = self.state(session_id)
            state.update(status="failed", reason=error_result(exc)["message"])
            self.save(state)
            self.log(session_id, state["cycles_started"], "failed", None, error_result(exc))
        finally:
            self.wakeups.pop(session_id, None)

    async def close(self):
        for session_id in list(self.tasks):
            self.stop(session_id)
        for task in list(self.tasks.values()):
            task.cancel()
        await asyncio.gather(*list(self.tasks.values()), return_exceptions=True)
