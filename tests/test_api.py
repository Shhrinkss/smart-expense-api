"""Tests for the Smart Expense API.

Each test gets its own temporary database, so nothing here can
touch a real expenses.db file.
"""

import pytest
from fastapi.testclient import TestClient

from src.main import create_app


@pytest.fixture()
def client(tmp_path):
    app = create_app(str(tmp_path / "test_expenses.db"))
    with TestClient(app) as test_client:
        yield test_client


def add_expense(client, amount=250, category="food", date="2026-12-05", description="Lunch"):
    response = client.post(
        "/expenses",
        json={
            "amount": amount,
            "category": category,
            "description": description,
            "date": date,
        },
    )
    assert response.status_code == 201
    return response.json()


def test_create_and_get_expense(client):
    created = add_expense(client)
    assert created["category"] == "food"
    assert created["amount"] == 250

    response = client.get(f"/expenses/{created['id']}")
    assert response.status_code == 200
    assert response.json()["description"] == "Lunch"


def test_get_missing_expense_returns_404(client):
    assert client.get("/expenses/999").status_code == 404


def test_invalid_expense_is_rejected(client):
    # Amount has to be positive, and the date has to be a real date.
    bad_amount = client.post(
        "/expenses",
        json={"amount": -10, "category": "food", "description": "", "date": "2026-12-05"},
    )
    assert bad_amount.status_code == 422

    bad_date = client.post(
        "/expenses",
        json={"amount": 10, "category": "food", "description": "", "date": "not-a-date"},
    )
    assert bad_date.status_code == 422


def test_list_with_category_and_month_filters(client):
    add_expense(client, amount=250, category="food", date="2026-12-05")
    add_expense(client, amount=120, category="travel", date="2026-12-10")
    add_expense(client, amount=300, category="food", date="2026-11-02")

    assert len(client.get("/expenses").json()) == 3
    assert len(client.get("/expenses", params={"category": "food"}).json()) == 2
    december = client.get("/expenses", params={"month": "2026-12"}).json()
    assert len(december) == 2
    food_in_december = client.get(
        "/expenses", params={"category": "food", "month": "2026-12"}
    ).json()
    assert len(food_in_december) == 1


def test_update_and_delete_expense(client):
    created = add_expense(client)

    updated = client.put(
        f"/expenses/{created['id']}",
        json={
            "amount": 400,
            "category": "food",
            "description": "Dinner with friends",
            "date": "2026-12-06",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["amount"] == 400

    assert client.delete(f"/expenses/{created['id']}").status_code == 204
    assert client.get(f"/expenses/{created['id']}").status_code == 404
    assert client.delete(f"/expenses/{created['id']}").status_code == 404


def test_monthly_summary_math(client):
    add_expense(client, amount=250, category="food", date="2026-12-05")
    add_expense(client, amount=150, category="food", date="2026-12-12")
    add_expense(client, amount=100, category="travel", date="2026-12-15")
    add_expense(client, amount=999, category="food", date="2026-11-30")  # other month

    summary = client.get("/summary/monthly", params={"month": "2026-12"}).json()
    assert summary["total_spent"] == 500
    assert summary["expense_count"] == 3
    assert summary["average_expense"] == pytest.approx(166.67)
    assert summary["top_category"] == {"category": "food", "total": 400}


def test_category_summary(client):
    add_expense(client, amount=250, category="food", date="2026-12-05")
    add_expense(client, amount=100, category="travel", date="2026-12-15")

    summary = client.get("/summary/categories", params={"month": "2026-12"}).json()
    assert summary["total_spent"] == 350
    totals = {item["category"]: item["total"] for item in summary["categories"]}
    assert totals == {"food": 250, "travel": 100}


def test_budget_alert_triggers_at_threshold(client):
    budget = client.post(
        "/budgets", json={"category": "food", "month": "2026-12", "amount": 1000}
    )
    assert budget.status_code == 201

    add_expense(client, amount=500, category="food", date="2026-12-05")
    alerts = client.get("/budget-alerts", params={"month": "2026-12"}).json()["alerts"]
    assert alerts == []  # only 50% used, below the default 80% warning line

    add_expense(client, amount=350, category="food", date="2026-12-20")
    alerts = client.get("/budget-alerts", params={"month": "2026-12"}).json()["alerts"]
    assert len(alerts) == 1
    assert alerts[0]["category"] == "food"
    assert alerts[0]["percent_used"] == 85.0
    assert alerts[0]["level"] == "warning"
    assert alerts[0]["remaining"] == 150


def test_budget_alert_when_exceeded(client):
    client.post("/budgets", json={"category": "travel", "month": "2026-12", "amount": 500})
    add_expense(client, amount=600, category="travel", date="2026-12-08")

    alerts = client.get("/budget-alerts", params={"month": "2026-12"}).json()["alerts"]
    assert alerts[0]["level"] == "exceeded"
    assert alerts[0]["percent_used"] == 120.0


def test_setting_same_budget_twice_updates_it(client):
    client.post("/budgets", json={"category": "food", "month": "2026-12", "amount": 1000})
    client.post("/budgets", json={"category": "food", "month": "2026-12", "amount": 1500})

    budgets = client.get("/budgets", params={"month": "2026-12"}).json()
    assert len(budgets) == 1
    assert budgets[0]["amount"] == 1500
