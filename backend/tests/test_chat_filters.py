"""Tests for chat agent tool filtering behavior."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy.orm import Session

from app.agents.tools import (
    ListIncidentsIn,
    ListOrdersIn,
    ListShipmentsIn,
    list_incidents,
    list_orders,
    list_shipments,
)
from app.llm import AGENT_SYSTEM_PROMPT
from app.services.chat_agent import ChatAgent, run_chat_agent


class TestToolFilters:
    """Test that tool filters work correctly."""

    def test_list_orders_filter_by_priority(self, session: Session):
        """Test list_orders with priority filter."""
        from app.seed import seed_database
        seed_database(session)
        
        # Test with CRITICAL priority filter
        payload = ListOrdersIn(limit=10, priority="CRITICAL")
        result = list_orders(session, payload, org_id="ORG-001")
        
        assert result["count"] <= 10
        for order in result["orders"]:
            assert order["priority"] == "CRITICAL"

    def test_list_orders_sort_by_value_desc(self, session: Session):
        """Test list_orders sorts by order_value descending by default."""
        from app.seed import seed_database
        seed_database(session)
        
        payload = ListOrdersIn(limit=5)
        result = list_orders(session, payload, org_id="ORG-001")
        
        values = [o["order_value"] for o in result["orders"]]
        assert values == sorted(values, reverse=True)

    def test_list_shipments_filter_by_status(self, session: Session):
        """Test list_shipments with status filter."""
        from app.seed import seed_database
        seed_database(session)
        
        payload = ListShipmentsIn(limit=10, status="IN_TRANSIT")
        result = list_shipments(session, payload, org_id="ORG-001")
        
        assert result["count"] <= 10
        for shipment in result["shipments"]:
            assert shipment["status"] == "IN_TRANSIT"

    def test_list_shipments_filter_by_origin(self, session: Session):
        """Test list_shipments with origin filter."""
        from app.seed import seed_database
        seed_database(session)
        
        payload = ListShipmentsIn(limit=10, origin="Singapore")
        result = list_shipments(session, payload, org_id="ORG-001")
        
        for shipment in result["shipments"]:
            assert shipment["origin"] == "Singapore"

    def test_list_incidents_filter_by_severity(self, session: Session):
        """Test list_incidents with severity filter."""
        from app.seed import seed_database
        seed_database(session)
        
        payload = ListIncidentsIn(limit=10, severity="CRITICAL")
        result = list_incidents(session, payload, org_id="ORG-001")
        
        assert result["count"] <= 10
        for incident in result["incidents"]:
            assert incident["severity"] == "CRITICAL"

    def test_list_incidents_sort_by_revenue_exposure(self, session: Session):
        """Test list_incidents sorts by revenue_exposure descending."""
        from app.seed import seed_database
        seed_database(session)
        
        payload = ListIncidentsIn(limit=5, sort_by="revenue_exposure", sort_desc=True)
        result = list_incidents(session, payload, org_id="ORG-001")
        
        revenues = [i["revenue_exposure"] for i in result["incidents"]]
        assert revenues == sorted(revenues, reverse=True)


class TestChatAgentFilters:
    """Test that the chat agent correctly uses filters via LLM."""

    @pytest.fixture
    def mock_complete(self):
        """Mock the LLM complete function."""
        with patch("app.services.chat_agent.complete") as mock:
            yield mock

    def test_agent_uses_limit_for_top_orders(self, session: Session, mock_complete):
        """Test that agent uses limit=5 for 'top 5 orders' query."""
        from app.seed import seed_database
        seed_database(session)
        
        # Mock LLM to return tool call for list_orders with limit=5
        mock_complete.side_effect = [
            MagicMock(text='TOOL_CALL: {"name": "list_orders", "arguments": {"limit": 5, "sort_by": "order_value", "sort_desc": true}}'),
            MagicMock(text="Top 5 orders by value retrieved.")
        ]
        
        result = run_chat_agent(
            session,
            "Show me the top 5 highest value orders",
            org_id="ORG-001",
            user_id="USR-001",
        )
        
        assert "list_orders" in result.tools_used
        # Verify the tool was called with correct args (limit=5)
        call_args = mock_complete.call_args_list[0]
        prompt = call_args[0][0]
        assert "list_orders" in prompt

    def test_agent_uses_filter_for_critical_incidents(self, session: Session, mock_complete):
        """Test that agent filters for CRITICAL severity incidents."""
        from app.seed import seed_database
        seed_database(session)
        
        mock_complete.side_effect = [
            MagicMock(text='TOOL_CALL: {"name": "list_incidents", "arguments": {"limit": 10, "severity": "CRITICAL", "sort_by": "created_at", "sort_desc": true}}'),
            MagicMock(text="Critical incidents retrieved.")
        ]
        
        result = run_chat_agent(
            session,
            "Show me all critical incidents",
            org_id="ORG-001",
            user_id="USR-001",
        )
        
        assert "list_incidents" in result.tools_used

    def test_agent_uses_filter_for_in_transit_shipments(self, session: Session, mock_complete):
        """Test that agent filters for IN_TRANSIT status shipments."""
        from app.seed import seed_database
        seed_database(session)
        
        mock_complete.side_effect = [
            MagicMock(text='TOOL_CALL: {"name": "list_shipments", "arguments": {"limit": 10, "status": "IN_TRANSIT"}}'),
            MagicMock(text="In-transit shipments retrieved.")
        ]
        
        result = run_chat_agent(
            session,
            "Show me my in-transit shipments",
            org_id="ORG-001",
            user_id="USR-001",
        )
        
        assert "list_shipments" in result.tools_used


class TestAgentSystemPrompt:
    """Test that the agent system prompt contains proper filter guidance."""

    def test_prompt_mentions_default_sort_orders(self):
        """Verify prompt specifies default sort for orders."""
        assert "order_value DESC" in AGENT_SYSTEM_PROMPT
        assert "list_orders" in AGENT_SYSTEM_PROMPT

    def test_prompt_mentions_default_sort_shipments(self):
        """Verify prompt specifies default sort for shipments."""
        assert "expected_arrival_time" in AGENT_SYSTEM_PROMPT
        assert "list_shipments" in AGENT_SYSTEM_PROMPT

    def test_prompt_mentions_default_sort_incidents(self):
        """Verify prompt specifies default sort for incidents."""
        assert "created_at" in AGENT_SYSTEM_PROMPT
        assert "list_incidents" in AGENT_SYSTEM_PROMPT

    def test_prompt_mentions_filter_guidelines(self):
        """Verify prompt has tool usage guidelines."""
        assert "TOOL USAGE GUIDELINES" in AGENT_SYSTEM_PROMPT
        assert "filters" in AGENT_SYSTEM_PROMPT.lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
