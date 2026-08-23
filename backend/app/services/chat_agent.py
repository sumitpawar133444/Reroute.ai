"""LLM-powered chat agent with tool use for natural language query understanding."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.agents.tools import TOOL_REGISTRY, ToolError
from app.llm import AGENT_SYSTEM_PROMPT, LLMError, complete
from app.services.chat_queries import ChatQueryService


logger = logging.getLogger(__name__)

# In-memory conversation history storage (per user)
# In production, this should use Redis or a database
_CONVERSATION_HISTORY: dict[str, list[dict[str, str]]] = {}
_MAX_HISTORY_TURNS = 5  # Keep last 5 exchanges (user + assistant)

# Tool descriptions for the LLM
TOOL_DESCRIPTIONS = {
    "get_shipment_details": {
        "description": "Look up detailed information for a specific shipment by ID",
        "parameters": {"type": "object", "properties": {"shipment_id": {"type": "string"}}, "required": ["shipment_id"]},
    },
    "get_order_details": {
        "description": "Look up detailed information for a specific order by ID",
        "parameters": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]},
    },
    "get_customer_priority": {
        "description": "Look up a customer's priority tier and details",
        "parameters": {"type": "object", "properties": {"customer_id": {"type": "string"}}, "required": ["customer_id"]},
    },
    "get_affected_shipments": {
        "description": "Analyze the impact of a disruption event on shipments",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {"type": "string"},
                "event_type": {"type": "string", "default": "PORT_CLOSURE"},
                "expected_duration_hours": {"type": "number", "default": 24},
                "affected_modes": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["location"],
        },
    },
    "get_route_options": {
        "description": "Get rerouting options for specific shipments given a disruption",
        "parameters": {
            "type": "object",
            "properties": {
                "shipment_ids": {"type": "array", "items": {"type": "string"}},
                "event_type": {"type": "string"},
                "location": {"type": "string"},
            },
            "required": ["shipment_ids", "event_type", "location"],
        },
    },
    "get_carrier_rates": {
        "description": "Look up carrier information and base rates",
        "parameters": {"type": "object", "properties": {"carrier_id": {"type": "string"}}, "required": ["carrier_id"]},
    },
    "calculate_inventory_transfer": {
        "description": "Calculate inventory transfer plan for a disrupted location",
        "parameters": {"type": "object", "properties": {"location": {"type": "string"}}, "required": ["location"]},
    },
    "check_approval_threshold": {
        "description": "Check if a given cost and risk level requires human approval",
        "parameters": {
            "type": "object",
            "properties": {
                "additional_cost": {"type": "number"},
                "risk_level": {"type": "string"},
            },
            "required": ["additional_cost", "risk_level"],
        },
    },
    "list_orders": {
        "description": "List orders with optional filters (status, priority) and sorting (by order_value, required_delivery_date, order_id). Default sorts by order_value descending (highest value first).",
        "parameters": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "default": 25},
                "status": {"type": "string", "description": "Filter by order status (e.g., IN_TRANSIT, CONFIRMED, DELIVERED)"},
                "priority": {"type": "string", "description": "Filter by priority (CRITICAL, HIGH, STANDARD)"},
                "sort_by": {"type": "string", "enum": ["order_value", "required_delivery_date", "order_id"], "default": "order_value"},
                "sort_desc": {"type": "boolean", "default": True},
            },
        },
    },
    "list_shipments": {
        "description": "List shipments with optional filters (status, origin, destination) and sorting (by expected_arrival_time, departure_time, shipment_id). Default sorts by expected_arrival_time ascending.",
        "parameters": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "default": 25},
                "status": {"type": "string", "description": "Filter by shipment status (e.g., IN_TRANSIT, DELIVERED, DELAYED)"},
                "origin": {"type": "string", "description": "Filter by origin location"},
                "destination": {"type": "string", "description": "Filter by destination location"},
                "sort_by": {"type": "string", "enum": ["expected_arrival_time", "departure_time", "shipment_id"], "default": "expected_arrival_time"},
                "sort_desc": {"type": "boolean", "default": False},
            },
        },
    },
    "list_incidents": {
        "description": "List incidents with optional filters (status, severity) and sorting (by created_at, revenue_exposure, incident_id). Default sorts by created_at descending (most recent first).",
        "parameters": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "default": 25},
                "status": {"type": "string", "description": "Filter by incident status (e.g., OPEN, PROCESSING, ESCALATED)"},
                "severity": {"type": "string", "description": "Filter by severity (CRITICAL, HIGH, MEDIUM, LOW)"},
                "sort_by": {"type": "string", "enum": ["created_at", "revenue_exposure", "incident_id"], "default": "created_at"},
                "sort_desc": {"type": "boolean", "default": True},
            },
        },
    },
    "list_notifications": {
        "description": "List notifications with optional unread filter. Default shows most recent first.",
        "parameters": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "default": 25},
                "unread_only": {"type": "boolean", "default": False},
            },
        },
    },
}


@dataclass(frozen=True)
class AgentResult:
    answer: str
    tools_used: list[str]
    intent: str
    record_ids: list[str]


class ChatAgent:
    """LLM-powered agent that uses tools to answer operational questions."""

    def __init__(self, session: Session, *, org_id: str, user_id: str, history: list[dict[str, str]] | None = None) -> None:
        self.session = session
        self.org_id = org_id
        self.user_id = user_id
        self.tools_used: list[str] = []
        self.record_ids: list[str] = []
        self._fallback_service = ChatQueryService(session, org_id=org_id, user_id=user_id)
        self._history = history or []

    def _call_tool(self, name: str, kwargs: dict[str, Any]) -> dict[str, Any]:
        """Execute a tool with organization-scoped session."""
        if name not in TOOL_REGISTRY:
            raise ToolError("UNKNOWN_TOOL", f"Tool '{name}' not found", 400)

        tool_fn = TOOL_REGISTRY[name]
        try:
            incident_id = kwargs.pop("incident_id", None)

            # Handle list tools that expect Pydantic models
            if name == "list_orders":
                from app.agents.tools import ListOrdersIn
                payload = ListOrdersIn(**kwargs)
                result = tool_fn(self.session, payload, incident_id=incident_id, org_id=self.org_id)
            elif name == "list_shipments":
                from app.agents.tools import ListShipmentsIn
                payload = ListShipmentsIn(**kwargs)
                result = tool_fn(self.session, payload, incident_id=incident_id, org_id=self.org_id)
            elif name == "list_incidents":
                from app.agents.tools import ListIncidentsIn
                payload = ListIncidentsIn(**kwargs)
                result = tool_fn(self.session, payload, incident_id=incident_id, org_id=self.org_id)
            elif name == "list_notifications":
                # list_notifications takes individual args
                result = tool_fn(self.session, **kwargs, incident_id=incident_id, org_id=self.org_id)
            else:
                # Other tools take individual args
                result = tool_fn(self.session, **kwargs, incident_id=incident_id, org_id=self.org_id)

            self.tools_used.append(name)
            return result
        except ToolError:
            raise
        except Exception as exc:
            raise ToolError("TOOL_FAILURE", f"{name} failed: {exc}", 500) from exc

    def _build_tool_prompt(self) -> str:
        """Build a prompt describing available tools for the LLM."""
        lines = ["Available tools (call via JSON tool_calls):"]
        for name, spec in TOOL_DESCRIPTIONS.items():
            params = json.dumps(spec["parameters"], separators=(",", ":"))
            lines.append(f"- {name}: {spec['description']} | Parameters: {params}")
        return "\n".join(lines)

    def run(self, question: str) -> AgentResult:
        """Run the agent to answer a question."""
        self.tools_used = []
        self.record_ids = []

        tool_prompt = self._build_tool_prompt()

        # Build conversation history context
        history_context = ""
        if self._history:
            history_lines = ["Previous conversation:"]
            for msg in self._history[-_MAX_HISTORY_TURNS * 2:]:  # Keep last N turns
                role = "User" if msg["role"] == "user" else "Assistant"
                history_lines.append(f"{role}: {msg['content'][:500]}")
            history_context = "\n".join(history_lines) + "\n\n"

        prompt = (
            f"{tool_prompt}\n\n"
            f"{history_context}"
            f"User question: {question}\n\n"
            "Think step by step. Decide which tools to call, then call them. "
            "After getting results, synthesize a clear, well-formatted answer. "
            "If no tools are needed, answer directly."
        )

        try:
            # First LLM call - decides which tools to use
            completion = complete(
                prompt,
                system=AGENT_SYSTEM_PROMPT,
                max_tokens=1024,
            )
            response_text = completion.text.strip()

            # Parse tool calls from response
            tool_results = []
            for line in response_text.split("\n"):
                if line.strip().startswith("TOOL_CALL:"):
                    try:
                        call_json = line.strip()[len("TOOL_CALL:"):].strip()
                        call = json.loads(call_json)
                        name = call.get("name")
                        args = call.get("arguments", {})
                        if name in TOOL_REGISTRY:
                            result = self._call_tool(name, args)
                            tool_results.append((name, result))
                            if isinstance(result, dict):
                                for key in ["shipment_id", "order_id", "customer_id", "incident_id", "notification_id"]:
                                    if key in result:
                                        self.record_ids.append(result[key])
                                if "candidates" in result:
                                    for cand in result["candidates"]:
                                        if "shipment_id" in cand:
                                            self.record_ids.append(cand["shipment_id"])
                    except json.JSONDecodeError:
                        pass

            # Second LLM call - synthesize answer from tool results
            if tool_results:
                facts_text = "\n\n".join(
                    f"Tool: {name}\nResult: {json.dumps(result, default=str, ensure_ascii=False)}"
                    for name, result in tool_results
                )
                synthesis_prompt = (
                    f"User question: {question}\n\n"
                    f"Tool results:\n{facts_text}\n\n"
                    "Synthesize a clear, well-formatted Markdown answer for an operations professional. "
                    "Use tables for structured data. Be concise."
                )
                synthesis = complete(synthesis_prompt, system=AGENT_SYSTEM_PROMPT, max_tokens=1024)
                answer = synthesis.text.strip()[:4000]
            else:
                answer = response_text[:4000]

            intent = self._infer_intent(question, self.tools_used)

            return AgentResult(
                answer=answer,
                tools_used=self.tools_used,
                intent=intent,
                record_ids=list(set(self.record_ids)),
            )

        except LLMError as exc:
            logger.warning("chat_agent_llm_unavailable", extra={"error": str(exc)})
            # Fallback to deterministic query service
            return self._run_fallback(question)
        except RuntimeError as exc:
            logger.error("chat_agent_error", extra={"error": str(exc)})
            return self._run_fallback(question)

    def _run_fallback(self, question: str) -> AgentResult:
        """Run deterministic fallback when LLM is unavailable."""
        try:
            query = self._fallback_service.resolve(question)
            return AgentResult(
                answer=query.fallback_answer,
                tools_used=[],
                intent=query.intent,
                record_ids=list(query.record_ids),
            )
        except RuntimeError:
            return AgentResult(
                answer="I'm currently unable to process your question. Please try again later.",
                tools_used=[],
                intent="error",
                record_ids=[],
            )

    def _infer_intent(self, question: str, tools_used: list[str]) -> str:
        """Infer the intent from the question and tools used."""
        q = question.lower()
        if tools_used:
            return f"agent.{tools_used[0]}"
        if any(w in q for w in ("shipment", "delivery")):
            return "agent.shipments"
        if any(w in q for w in ("order",)):
            return "agent.orders"
        if any(w in q for w in ("incident", "disruption")):
            return "agent.incidents"
        if any(w in q for w in ("notification", "alert")):
            return "agent.notifications"
        if any(w in q for w in ("dashboard", "summary", "overview")):
            return "agent.dashboard"
        return "agent.general"


def run_chat_agent(
    session: Session,
    question: str,
    *,
    org_id: str,
    user_id: str,
    history: list[dict[str, str]] | None = None,
) -> AgentResult:
    """Entry point for the chat agent."""
    agent = ChatAgent(session, org_id=org_id, user_id=user_id, history=history)
    return agent.run(question)


def update_conversation_history(user_id: str, question: str, answer: str) -> None:
    """Update the conversation history with a new exchange."""
    if user_id not in _CONVERSATION_HISTORY:
        _CONVERSATION_HISTORY[user_id] = []

    _CONVERSATION_HISTORY[user_id].extend([
        {"role": "user", "content": question},
        {"role": "assistant", "content": answer},
    ])

    # Trim to max history
    max_messages = _MAX_HISTORY_TURNS * 2
    if len(_CONVERSATION_HISTORY[user_id]) > max_messages:
        _CONVERSATION_HISTORY[user_id] = _CONVERSATION_HISTORY[user_id][-max_messages:]


def get_conversation_history(user_id: str) -> list[dict[str, str]]:
    """Get the conversation history for a user."""
    return _CONVERSATION_HISTORY.get(user_id, [])