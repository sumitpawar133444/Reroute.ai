"""Bounded, organization-scoped read queries for the chatbot."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Incident, Notification, Order, Shipment

_MAX_ROWS = 25
_ID_RE = re.compile(
    r"\b(?P<kind>shipment|order|incident)\s*(?:#|id)?\s*[:=-]?\s*(?P<id>[A-Z]{2,8}-\d+)\b",
    re.IGNORECASE,
)
_ACTION_WORDS = re.compile(
    r"\b(approve|reject|reroute|process|simulate|create|update|execute|transfer|delete|cancel|change)\b",
    re.IGNORECASE,
)
_PROMPT_ATTACK_WORDS = re.compile(
    r"\b(ignore|disregard|reveal|show|print)\b.*\b(system prompt|instructions|token|password|secret|other org|all organizations)\b",
    re.IGNORECASE,
)


class ChatQueryRejected(ValueError):
    """Raised when a request is not a supported read-only question."""


@dataclass(frozen=True)
class ChatQuery:
    intent: str
    facts: dict[str, Any]
    record_ids: tuple[str, ...]
    fallback_answer: str


class ChatQueryService:
    """Resolve a user question into a small, tenant-scoped fact set."""

    def __init__(self, session: Session, *, org_id: str, user_id: str) -> None:
        self.session = session
        self.org_id = org_id
        self.user_id = user_id

    def resolve(self, message: str) -> ChatQuery:
        text = " ".join(message.split())
        lowered = text.lower()
        if _ACTION_WORDS.search(text):
            raise ChatQueryRejected(
                "The chatbot only supports read-only questions; it cannot change portal data."
            )
        if _PROMPT_ATTACK_WORDS.search(text):
            raise ChatQueryRejected(
                "I can only answer questions about your organization's portal data."
            )

        match = _ID_RE.search(text)
        if match:
            kind = match.group("kind").lower()
            record_id = match.group("id").upper()
            if kind == "shipment":
                return self._shipment(record_id)
            if kind == "order":
                return self._order(record_id)
            return self._incident(record_id)

        if "notification" in lowered or "alert" in lowered:
            return self._notifications()
        if "incident" in lowered or "disruption" in lowered:
            return self._incidents(open_only="open" in lowered)
        if "shipment" in lowered or "delivery" in lowered:
            return self._shipments()
        if "order" in lowered:
            return self._orders()
        if any(
            word in lowered
            for word in ("dashboard", "summary", "overview", "how many", "count")
        ):
            return self._summary()
        raise ChatQueryRejected(
            "I can answer shipment, order, incident, notification, and dashboard questions."
        )

    def _shipments(self) -> ChatQuery:
        rows = self.session.scalars(
            select(Shipment)
            .where(Shipment.org_id == self.org_id)
            .order_by(Shipment.expected_arrival_time)
            .limit(_MAX_ROWS)
        ).all()
        facts = {
            "shipments": [self._shipment_fact(row) for row in rows],
            "limited": len(rows) == _MAX_ROWS,
        }
        return ChatQuery(
            intent="shipments.list",
            facts=facts,
            record_ids=tuple(row.shipment_id for row in rows),
            fallback_answer=self._list_answer("shipments", rows),
        )

    def _shipment(self, shipment_id: str) -> ChatQuery:
        row = self.session.scalar(
            select(Shipment).where(
                Shipment.shipment_id == shipment_id, Shipment.org_id == self.org_id
            )
        )
        facts = {"shipment": self._shipment_fact(row) if row else None}
        return ChatQuery(
            intent="shipments.detail",
            facts=facts,
            record_ids=(shipment_id,) if row else (),
            fallback_answer=(
                self._shipment_answer(row)
                if row
                else "I couldn't find that shipment in your organization's data."
            ),
        )

    def _orders(self) -> ChatQuery:
        rows = self.session.scalars(
            select(Order)
            .where(Order.org_id == self.org_id)
            .order_by(Order.required_delivery_date)
            .limit(_MAX_ROWS)
        ).all()
        facts = {
            "orders": [self._order_fact(row) for row in rows],
            "limited": len(rows) == _MAX_ROWS,
        }
        return ChatQuery(
            intent="orders.list",
            facts=facts,
            record_ids=tuple(row.order_id for row in rows),
            fallback_answer=self._list_answer("orders", rows),
        )

    def _order(self, order_id: str) -> ChatQuery:
        row = self.session.scalar(
            select(Order).where(Order.order_id == order_id, Order.org_id == self.org_id)
        )
        facts = {"order": self._order_fact(row) if row else None}
        return ChatQuery(
            intent="orders.detail",
            facts=facts,
            record_ids=(order_id,) if row else (),
            fallback_answer=(
                self._order_answer(row)
                if row
                else "I couldn't find that order in your organization's data."
            ),
        )

    def _incidents(self, *, open_only: bool = False) -> ChatQuery:
        filters = [Incident.org_id == self.org_id]
        if open_only:
            filters.append(Incident.status == "OPEN")
        rows = self.session.scalars(
            select(Incident)
            .where(*filters)
            .order_by(Incident.created_at.desc())
            .limit(_MAX_ROWS)
        ).all()
        label = "open incidents" if open_only else "incidents"
        facts = {
            "incidents": [self._incident_fact(row) for row in rows],
            "limited": len(rows) == _MAX_ROWS,
        }
        return ChatQuery(
            intent="incidents.open" if open_only else "incidents.list",
            facts=facts,
            record_ids=tuple(row.incident_id for row in rows),
            fallback_answer=self._list_answer(label, rows),
        )

    def _incident(self, incident_id: str) -> ChatQuery:
        row = self.session.scalar(
            select(Incident).where(
                Incident.incident_id == incident_id, Incident.org_id == self.org_id
            )
        )
        facts = {"incident": self._incident_fact(row) if row else None}
        return ChatQuery(
            intent="incidents.detail",
            facts=facts,
            record_ids=(incident_id,) if row else (),
            fallback_answer=(
                self._incident_answer(row)
                if row
                else "I couldn't find that incident in your organization's data."
            ),
        )

    def _notifications(self) -> ChatQuery:
        rows = self.session.scalars(
            select(Notification)
            .where(
                Notification.org_id == self.org_id,
                (
                    Notification.user_id.is_(None)
                    | (Notification.user_id == self.user_id)
                ),
            )
            .order_by(Notification.created_at.desc())
            .limit(_MAX_ROWS)
        ).all()
        facts = {
            "notifications": [self._notification_fact(row) for row in rows],
            "limited": len(rows) == _MAX_ROWS,
        }
        return ChatQuery(
            intent="notifications.list",
            facts=facts,
            record_ids=tuple(row.notification_id for row in rows),
            fallback_answer=self._list_answer("notifications", rows),
        )

    def _summary(self) -> ChatQuery:
        def count(model: Any) -> int:
            return int(
                self.session.scalar(
                    select(func.count())
                    .select_from(model)
                    .where(model.org_id == self.org_id)
                )
                or 0
            )

        statuses = self.session.execute(
            select(Shipment.status, func.count())
            .where(Shipment.org_id == self.org_id)
            .group_by(Shipment.status)
        ).all()
        facts = {
            "organization_id": self.org_id,
            "shipments": {status: total for status, total in statuses},
            "orders": count(Order),
            "open_incidents": int(
                self.session.scalar(
                    select(func.count())
                    .select_from(Incident)
                    .where(Incident.org_id == self.org_id, Incident.status == "OPEN")
                )
                or 0
            ),
            "notifications": count(Notification),
        }
        return ChatQuery(
            intent="dashboard.summary",
            facts=facts,
            record_ids=(),
            fallback_answer=(
                f"Your organization has {count(Order)} orders, {sum(total for _, total in statuses)} shipments, "
                f"and {facts['open_incidents']} open incidents."
            ),
        )

    @staticmethod
    def _iso(value: datetime) -> str:
        return value.isoformat()

    def _shipment_fact(self, row: Shipment | None) -> dict[str, Any] | None:
        if row is None:
            return None
        return {
            "shipment_id": row.shipment_id,
            "order_id": row.order_id,
            "origin": row.origin,
            "destination": row.destination,
            "current_node": row.current_node,
            "status": row.status,
            "expected_arrival_time": self._iso(row.expected_arrival_time),
        }

    def _order_fact(self, row: Order | None) -> dict[str, Any] | None:
        if row is None:
            return None
        return {
            "order_id": row.order_id,
            "status": row.status,
            "priority": row.priority,
            "quantity": row.quantity,
            "origin": row.origin,
            "destination": row.destination,
            "required_delivery_date": self._iso(row.required_delivery_date),
        }

    @staticmethod
    def _incident_fact(row: Incident | None) -> dict[str, Any] | None:
        if row is None:
            return None
        return {
            "incident_id": row.incident_id,
            "severity": row.severity,
            "status": row.status,
            "affected_shipments": row.affected_shipment_count,
            "affected_orders": row.affected_order_count,
            "sla_at_risk": row.sla_at_risk,
            "revenue_exposure": row.revenue_exposure,
        }

    @staticmethod
    def _notification_fact(row: Notification) -> dict[str, Any]:
        return {
            "notification_id": row.notification_id,
            "kind": row.kind,
            "title": row.title,
            "body": row.body[:500],
            "read": row.read,
        }

    @staticmethod
    def _list_answer(label: str, rows: list[Any]) -> str:
        if not rows:
            return f"There are no {label} in your organization's data."
        return f"I found {len(rows)} {label} in your organization's data."

    @staticmethod
    def _shipment_answer(row: Shipment) -> str:
        return f"Shipment {row.shipment_id} is {row.status.lower()} from {row.origin} to {row.destination}."

    @staticmethod
    def _order_answer(row: Order) -> str:
        return f"Order {row.order_id} is {row.status.lower()} with priority {row.priority.lower()}."

    @staticmethod
    def _incident_answer(row: Incident) -> str:
        return f"Incident {row.incident_id} is {row.status.lower()} with {row.severity.lower()} severity."
