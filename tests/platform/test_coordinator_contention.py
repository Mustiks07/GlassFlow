"""Real WAL writer contention: queue tick and a consumed spawn-worker message.

The barriers select transaction boundaries, not an arbitrary lucky sleep. Only
test connections use a short SQLite busy timeout; the acceptance deadline is35s.
"""

import sqlite3
import threading
import time
import traceback

import pytest
from sqlalchemy import event, select

from glassflow.core.db import create_database
from glassflow.core.jobs import Coordinator, Handler, enqueue
from glassflow.core.models import DatasetRow, JobRow, ObjectRow
from glassflow.core.uow import write_transaction
from glassflow.modules.platform.runs import schedule_cards


def contention_worker(snapshot, context):
    """A real spawned process sends exactly one result, with no provider/solver."""
    return {"echo": snapshot["echo"]}


@pytest.fixture
def contention_database(tmp_path):
    engine, factory = create_database(tmp_path)

    @event.listens_for(engine, "checkout")
    def short_timeout(connection, _record, _proxy):
        connection.execute("PRAGMA busy_timeout=25")

    with write_transaction(factory) as session:
        session.add(DatasetRow(id="contention-dataset", name="Synthetic queue contention",
            mode="working", fingerprint="contention-regression", source_hashes={}, row_counts={}))
    try:
        yield engine, factory
    finally:
        engine.dispose()


class BeginBarrier:
    def __init__(self, engine, phase):
        self.phase = phase
        self.before = threading.Event()
        self.allow = threading.Event()
        self.busy = threading.Event()
        self.failed_begins = 0
        self.once = False
        event.listen(engine, "before_cursor_execute", self.before_cursor)
        event.listen(engine, "handle_error", self.on_error)

    def before_cursor(self, _connection, _cursor, statement, _parameters, _context, _many):
        if self.once or threading.current_thread().name != "glassflow-coordinator":
            return
        if statement.strip().upper() != "BEGIN IMMEDIATE":
            return
        functions = {frame.name for frame in traceback.extract_stack()}
        target = "schedule_cards" if self.phase == "tick" else "poll"
        if target not in functions:
            return
        self.once = True
        self.before.set()
        if not self.allow.wait(10):
            raise AssertionError("Test did not release transaction boundary barrier")

    def on_error(self, context):
        original = context.original_exception
        code = getattr(original, "sqlite_errorcode", None)
        if (threading.current_thread().name == "glassflow-coordinator"
                and context.statement.strip().upper() == "BEGIN IMMEDIATE"
                and isinstance(original, sqlite3.OperationalError)
                and code is not None and code & 255 in {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED}):
            self.failed_begins += 1
            self.busy.set()


def seed_job(factory):
    with write_transaction(factory) as session:
        row = enqueue(session, "contention-dataset", "contention", {"echo": "same-job-result"})
        return row.id


def await_result(coordinator, factory, job_id, deadline):
    while time.monotonic() < deadline:
        with factory() as session:
            row = session.get(JobRow, job_id)
            state, result = row.state, row.result
        assert coordinator.healthy, f"Coordinator died during authentic contention; job={state}"
        if state == "completed":
            return result
        assert state in {"queued", "running"}, state
        time.sleep(.02)
    raise AssertionError(f"The same queued job did not complete within35s; last state={state}")


@pytest.mark.parametrize("phase", ["tick", "poll_after_recv"])
def test_sqlite_writer_contention_keeps_same_job_and_received_result(contention_database, phase):
    engine, factory = contention_database
    barrier = BeginBarrier(engine, phase)
    hooks = []

    def persist(session, dataset_id, value):
        hooks.append(value)
        session.add(ObjectRow(dataset_id=dataset_id, kind="contention_result", id="only-result",
                              version=0, data=value))

    coordinator = Coordinator(factory, {"contention": Handler(contention_worker)},
        tick=(lambda: schedule_cards(factory)) if phase == "tick" else None,
        result_hooks={"contention": persist})
    lock = sqlite3.connect(engine.url.database, timeout=0)
    deadline = time.monotonic() + 35
    try:
        coordinator.start()
        if phase == "tick":
            assert barrier.before.wait(10), "Real schedule_cards did not reach its BEGIN"
        job_id = seed_job(factory)
        if phase == "poll_after_recv":
            # This barrier runs inside poll's BEGIN, after receiver.recv() has
            # removed the single result from the real worker's OS pipe.
            assert barrier.before.wait(10), "Spawn result did not reach poll transaction boundary"
        lock.execute("BEGIN IMMEDIATE")
        barrier.allow.set()
        assert barrier.busy.wait(5), "No authentic SQLite BUSY/LOCKED occurred"
        lock.rollback()
        result = await_result(coordinator, factory, job_id, deadline)
        assert result == {"echo": "same-job-result"}
        assert barrier.failed_begins >= 1
        assert hooks == [result], "Result hook must run once, with no replay of its body"
        with factory() as session:
            assert session.get(ObjectRow, ("contention-dataset", "contention_result", "only-result")).data == result
            jobs = session.scalars(select(JobRow)).all()
            assert [row.id for row in jobs] == [job_id]
            assert jobs[0].input["attempt_id"]
    finally:
        barrier.allow.set()
        lock.rollback()
        lock.close()
        coordinator.stop()
