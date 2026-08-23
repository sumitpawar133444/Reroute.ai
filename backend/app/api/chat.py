"""Authenticated, read-only chatbot endpoint with LLM-powered agent."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.llm import LLMError
from app.models import User
from app.schemas import ChatRequest, ChatResponse
from app.services.chat_agent import AgentResult, run_chat_agent, get_conversation_history, update_conversation_history
from app.services.chat_queries import ChatQueryRejected, ChatQueryService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat", tags=["chat"])


def _run_deterministic_fallback(
    query_service: ChatQueryService, message: str, request: Request, user: User
) -> ChatResponse:
    """Run the deterministic query service as fallback."""
    query = query_service.resolve(message)
    logger.info(
        "chat_fallback_completed",
        extra={
            "request_id": request.headers.get("X-Request-ID"),
            "user_id": user.user_id,
            "org_id": user.org_id,
            "intent": query.intent,
            "record_count": len(query.record_ids),
        },
    )
    return ChatResponse(
        answer=query.fallback_answer,
        intent=query.intent,
        record_ids=list(query.record_ids),
        read_only=True,
    )


@router.post("", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatResponse:
    # First, check if the request should be rejected (action words, prompt attacks)
    query_service = ChatQueryService(db, org_id=user.org_id, user_id=user.user_id)
    try:
        query_service.resolve(payload.message)
    except ChatQueryRejected as exc:
        logger.info(
            "chat_request_rejected",
            extra={
                "user_id": user.user_id,
                "org_id": user.org_id,
                "reason": "unsupported_or_action",
            },
        )
        return ChatResponse(answer=str(exc), intent="rejected", read_only=True)

    # Get conversation history for context
    history = get_conversation_history(user.user_id)

    # Run the LLM-powered agent with history
    try:
        result: AgentResult = run_chat_agent(
            db,
            payload.message,
            org_id=user.org_id,
            user_id=user.user_id,
            history=history,
        )

        # Update conversation history with this exchange
        update_conversation_history(user.user_id, payload.message, result.answer)

        logger.info(
            "chat_agent_completed",
            extra={
                "request_id": request.headers.get("X-Request-ID"),
                "user_id": user.user_id,
                "org_id": user.org_id,
                "intent": result.intent,
                "record_count": len(result.record_ids),
                "tools_used": result.tools_used,
            },
        )

        return ChatResponse(
            answer=result.answer,
            intent=result.intent,
            record_ids=result.record_ids,
            read_only=True,
        )

    except LLMError as exc:
        logger.warning(
            "chat_agent_llm_unavailable",
            extra={
                "user_id": user.user_id,
                "org_id": user.org_id,
                "error_type": type(exc).__name__,
            },
        )
        fallback_response = _run_deterministic_fallback(query_service, payload.message, request, user)
        # Update history with fallback response too
        update_conversation_history(user.user_id, payload.message, fallback_response.answer)
        return fallback_response
    except RuntimeError as exc:
        logger.error(
            "chat_agent_error",
            extra={
                "user_id": user.user_id,
                "org_id": user.org_id,
                "error": str(exc),
            },
        )
        fallback_response = _run_deterministic_fallback(query_service, payload.message, request, user)
        update_conversation_history(user.user_id, payload.message, fallback_response.answer)
        return fallback_response