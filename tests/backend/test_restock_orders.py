"""
Tests for restocking order API endpoints.
"""
from datetime import date, timedelta

import pytest

import main


@pytest.fixture(autouse=True)
def clear_restock_orders():
    """Reset the in-memory restock order store around each test.

    Orders live in a module-level list, so without this a POST in one test
    would leak into the next and make counts and order numbers order-dependent.
    """
    main.restock_orders.clear()
    yield
    main.restock_orders.clear()


def get_forecasts_by_sku(client):
    """Return demand forecasts keyed by SKU."""
    response = client.get("/api/demand")
    return {f["item_sku"]: f for f in response.json()}


class TestDemandForecastPricing:
    """Test that forecasts carry the fields restocking depends on."""

    def test_demand_forecasts_have_cost_and_lead_time(self, client):
        """Test that every forecast has a positive unit_cost and lead_time_days."""
        response = client.get("/api/demand")
        assert response.status_code == 200

        data = response.json()
        assert len(data) > 0
        for forecast in data:
            assert isinstance(forecast["unit_cost"], (int, float))
            assert isinstance(forecast["lead_time_days"], int)
            assert forecast["unit_cost"] > 0
            assert forecast["lead_time_days"] > 0


class TestRestockOrderEndpoints:
    """Test suite for restock order endpoints."""

    def test_get_restock_orders_empty(self, client):
        """Test that no orders are returned before any are submitted."""
        response = client.get("/api/restock-orders")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_restock_order(self, client):
        """Test submitting an order returns 201 with the full order structure."""
        payload = {"items": [{"item_sku": "WDG-001", "quantity": 10}], "budget": 10000}
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 201

        order = response.json()
        for field in [
            "id", "order_number", "created_date", "items", "total_cost",
            "budget", "lead_time_days", "expected_delivery", "status",
        ]:
            assert field in order
        assert order["order_number"] == "RST-0001"
        assert order["status"] == "Submitted"
        assert order["budget"] == 10000
        assert len(order["items"]) == 1
        assert order["items"][0]["item_name"]

    def test_restock_order_total_calculation(self, client):
        """Test that line and order totals are computed from server-side prices."""
        forecasts = get_forecasts_by_sku(client)
        payload = {
            "items": [
                {"item_sku": "WDG-001", "quantity": 10},
                {"item_sku": "GSK-203", "quantity": 25},
            ],
            "budget": 10000,
        }
        order = client.post("/api/restock-orders", json=payload).json()

        expected_total = 0
        for item in order["items"]:
            expected_line = item["quantity"] * forecasts[item["item_sku"]]["unit_cost"]
            assert item["unit_cost"] == forecasts[item["item_sku"]]["unit_cost"]
            assert abs(item["line_total"] - expected_line) < 0.01
            expected_total += expected_line
        assert abs(order["total_cost"] - expected_total) < 0.01

    def test_restock_order_lead_time_calculation(self, client):
        """Test that order lead time is the slowest item's, and delivery date follows."""
        forecasts = get_forecasts_by_sku(client)
        skus = ["WDG-001", "FLT-405", "CTL-330"]
        payload = {
            "items": [{"item_sku": sku, "quantity": 1} for sku in skus],
            "budget": 10000,
        }
        order = client.post("/api/restock-orders", json=payload).json()

        expected_lead = max(forecasts[sku]["lead_time_days"] for sku in skus)
        assert order["lead_time_days"] == expected_lead
        expected_delivery = date.today() + timedelta(days=expected_lead)
        assert order["expected_delivery"] == expected_delivery.isoformat()

    def test_get_restock_orders_newest_first(self, client):
        """Test that submitted orders are listed newest first."""
        for qty in (1, 2):
            payload = {"items": [{"item_sku": "WDG-001", "quantity": qty}], "budget": 1000}
            assert client.post("/api/restock-orders", json=payload).status_code == 201

        response = client.get("/api/restock-orders")
        assert response.status_code == 200
        data = response.json()
        assert [o["order_number"] for o in data] == ["RST-0002", "RST-0001"]

    def test_create_restock_order_over_budget(self, client):
        """Test that an order costing more than the budget is rejected."""
        payload = {"items": [{"item_sku": "WDG-001", "quantity": 100}], "budget": 10}
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 400
        assert "budget" in response.json()["detail"].lower()
        assert main.restock_orders == []

    def test_create_restock_order_unknown_sku(self, client):
        """Test that an unknown SKU is rejected."""
        payload = {"items": [{"item_sku": "NOPE-999", "quantity": 1}], "budget": 1000}
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 400
        assert "NOPE-999" in response.json()["detail"]

    def test_create_restock_order_empty_items(self, client):
        """Test that an order with no items is rejected."""
        response = client.post("/api/restock-orders", json={"items": [], "budget": 1000})
        assert response.status_code == 400

    def test_create_restock_order_zero_quantity(self, client):
        """Test that a non-positive quantity fails validation."""
        payload = {"items": [{"item_sku": "WDG-001", "quantity": 0}], "budget": 1000}
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 422

    def test_create_restock_order_duplicate_sku(self, client):
        """Test that the same SKU listed twice in one order is rejected."""
        payload = {
            "items": [
                {"item_sku": "WDG-001", "quantity": 1},
                {"item_sku": "WDG-001", "quantity": 2},
            ],
            "budget": 1000,
        }
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 400
        assert "once" in response.json()["detail"].lower()

    def test_create_restock_order_exceeds_demand_gap(self, client):
        """Test that quantities beyond the forecast demand gap are rejected."""
        forecast = get_forecasts_by_sku(client)["WDG-001"]
        gap = forecast["forecasted_demand"] - forecast["current_demand"]
        payload = {"items": [{"item_sku": "WDG-001", "quantity": gap + 1}], "budget": 1_000_000}
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 400
        assert "gap" in response.json()["detail"].lower()

        # Decreasing-demand items have no positive gap, so even one unit is rejected
        payload = {"items": [{"item_sku": "MTR-304", "quantity": 1}], "budget": 1_000_000}
        assert client.post("/api/restock-orders", json=payload).status_code == 400
