import uuid
from fastapi import APIRouter, Request, Depends
from sqlalchemy.orm import Session
from app.schemas import ChatRequest, ChatResponse
from app.tracing.tracer import start_trace, log_event
from app.llm.groq_client import MODEL_NAME
from app.database.database import get_db
from app.security.auth import verify_api_key
from app.pipeline import run_chat_pipeline
from app.security.pii import mask_pii
from app.config import settings

router = APIRouter()


def get_client_id(request: Request) -> str:
    hops = settings.trusted_proxy_hops
    forwarded = request.headers.get("x-forwarded-for", "")
    ips = [ip.strip() for ip in forwarded.split(",") if ip.strip()]
    if hops > 0 and len(ips) >= hops:
        return ips[-hops]
    return request.client.host


@router.post("/v1/chat/completions", response_model=ChatResponse)
async def chat_completions(
    payload: ChatRequest,
    request: Request,
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key),
):
    trace_id = str(uuid.uuid4())
    client_id = get_client_id(request)

    start_trace(db, trace_id, MODEL_NAME, mask_pii(payload.message))
    log_event(db, trace_id, "REQUEST_STARTED")

    result = run_chat_pipeline(db, trace_id, payload.message, client_id)

    return ChatResponse(**result)