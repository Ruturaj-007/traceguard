from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.models import Trace, TraceEvent

def _elapsed_ms(trace: Trace) -> float:
    started = trace.started_at
    if started.tzinfo is None:  # SQLite drops the timezone
        started = started.replace(tzinfo=timezone.utc)
    return round((trace.completed_at - started).total_seconds() * 1000, 2)

def fail_trace(db: Session, trace_id: str, status: str) -> None:
    trace = db.query(Trace).filter(Trace.trace_id == trace_id).first()
    trace.status = status
    trace.completed_at = datetime.now(timezone.utc)
    trace.latency_ms = _elapsed_ms(trace)
    db.commit()
    
def start_trace(db: Session, trace_id: str, model: str, prompt: str) -> None:
    trace = Trace(
        trace_id=trace_id,
        model=model,
        prompt=prompt,
        status="started",
        started_at=datetime.now(timezone.utc),
    )
    db.add(trace)
    db.commit()

def log_event(db: Session, trace_id: str, event_name: str) -> None:
    event = TraceEvent(trace_id = trace_id, event_name = event_name)
    db.add(event)
    db.commit()


def complete_trace(
    db: Session,
    trace_id: str,
    prompt: str,
    response: str,
    status: str,
    llm_latency_ms: float,
    prompt_tokens: int | None,
    completion_tokens: int | None,
    total_tokens: int | None,
) -> None:
    trace = db.query(Trace).filter(Trace.trace_id == trace_id).first()

    trace.prompt = prompt
    trace.response = response
    trace.status = status
    trace.completed_at = datetime.now(timezone.utc)
    trace.llm_latency_ms = llm_latency_ms
    trace.prompt_tokens = prompt_tokens
    trace.completion_tokens = completion_tokens
    trace.total_tokens = total_tokens

    trace.latency_ms = _elapsed_ms(trace)

    db.commit()


def get_trace(db: Session, trace_id: str) -> Trace | None:
    return db.query(Trace).filter(Trace.trace_id == trace_id).first()


def get_events(db: Session, trace_id: str) -> list[TraceEvent]:
    return (
        db.query(TraceEvent)
        .filter(TraceEvent.trace_id == trace_id)
        .order_by(TraceEvent.created_at.asc())
        .all()
    )