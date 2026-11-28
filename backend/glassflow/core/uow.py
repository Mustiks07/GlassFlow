import hashlib
import json
import sqlite3
import time
from contextlib import contextmanager
from contextvars import ContextVar

from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from glassflow.core.errors import AppError
from glassflow.core.models import AuditRow, IdempotencyRow, ObjectRow

_BEGIN_RETRY_SECONDS = ContextVar("glassflow_begin_retry_seconds", default=0)


@contextmanager
def transaction_admission_retries(seconds):
    """Background thread policy; HTTP transactions retain their normal fail-fast admission."""
    token = _BEGIN_RETRY_SECONDS.set(seconds)
    try:
        yield
    finally:
        _BEGIN_RETRY_SECONDS.reset(token)


def canonical_hash(body) -> str:
    return hashlib.sha256(
        json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def sqlite_busy(error):
    original = error.orig if isinstance(error, OperationalError) else None
    code = getattr(original, "sqlite_errorcode", None)
    return (isinstance(original, sqlite3.OperationalError) and isinstance(code, int)
            and code & 0xFF in {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED})


@contextmanager
def write_transaction(factory, *, begin_retry_seconds=None):
    """Reserve SQLite writer before reading versions. No CPU/network work inside."""
    seconds = _BEGIN_RETRY_SECONDS.get() if begin_retry_seconds is None else begin_retry_seconds
    deadline = time.monotonic() + max(0, seconds)
    while True:
        with factory() as session:
            try:
                session.execute(text("BEGIN IMMEDIATE"))
            except OperationalError as exc:
                if not sqlite_busy(exc) or time.monotonic() >= deadline:
                    raise
                # Failed admission only. A fresh Session is used after rollback/close.
            else:
                try:
                    yield session
                    session.commit()
                except BaseException:
                    session.rollback()
                    raise
                return  # Neither the body nor commit is ever replayed.
        time.sleep(0.025)


def idempotency_record(session, dataset_id, operation, key, body):
    """Read replay before checking mutable versions or doing expensive preparation."""
    if not key or len(key) > 128:
        raise AppError(422, "IDEMPOTENCY_KEY_REQUIRED", "Нужен Idempotency-Key длиной до 128 символов.")
    digest = canonical_hash(body)
    previous = session.get(IdempotencyRow, (dataset_id, operation, key))
    if previous:
        if previous.request_hash != digest:
            raise AppError(409, "IDEMPOTENCY_CONFLICT", "Ключ уже использован с другим запросом.")
    return previous


def idempotent(session, dataset_id, operation, key, body, action):
    previous = idempotency_record(session, dataset_id, operation, key, body)
    if previous is not None:
        return previous.result
    digest = canonical_hash(body)
    result = action()
    session.add(
        IdempotencyRow(
            dataset_id=dataset_id, operation=operation, key=key, request_hash=digest, result=result
        )
    )
    return result


def audit(session, dataset_id, action, object_id, correlation_id, **versions):
    session.add(
        AuditRow(
            dataset_id=dataset_id,
            action=action,
            object_id=object_id,
            correlation_id=correlation_id,
            versions=versions,
        )
    )


def get_object(session, dataset_id, kind, object_id, expected_version=None):
    row = session.get(ObjectRow, (dataset_id, kind, object_id))
    if row is None:
        raise AppError(404, "NOT_FOUND", "Объект не найден в этом наборе.")
    if expected_version is not None and row.version != expected_version:
        raise AppError(
            409,
            "VERSION_CONFLICT",
            "Объект изменен; перечитайте текущую версию.",
            conflicts=[f"{kind}:{object_id}:{row.version}"],
        )
    return row
