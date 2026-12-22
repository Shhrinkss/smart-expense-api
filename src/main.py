"""Smart Expense API.

A small FastAPI app I built to practise REST APIs and SQL together.
Expenses and monthly category budgets are stored in SQLite.
"""

import os
from datetime import date

from fastapi import FastAPI, HTTPException, Query, Response, status

from src.database import get_connection, init_db
from src.schemas import BudgetIn, BudgetOut, ExpenseIn, ExpenseOut, check_month

DEFAULT_DB_PATH = os.environ.get("EXPENSE_DB_PATH", "expenses.db")


def _expense_dict(row) -> dict:
    return {
        "id": row["id"],
        "amount": row["amount"],
        "category": row["category"],
        "description": row["description"],
        "date": row["date"],
    }


def create_app(db_path: str | None = None) -> FastAPI:
    """Build the app. Tests pass a temp db_path so they never touch real data."""
    db_path = db_path or DEFAULT_DB_PATH
    init_db(db_path)

    app = FastAPI(
        title="Smart Expense API",
        description="Track expenses, monthly summaries and category budgets.",
        version="1.0.0",
    )
    app.state.db_path = db_path

    def month_or_current(month: str | None) -> str:
        if month is None:
            return date.today().strftime("%Y-%m")
        try:
            return check_month(month)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/")
    def home():
        return {"message": "Smart Expense API is running", "docs": "/docs"}

    # ---------- expenses ----------

    @app.post("/expenses", response_model=ExpenseOut, status_code=status.HTTP_201_CREATED)
    def create_expense(payload: ExpenseIn):
        with get_connection(db_path) as conn:
            cursor = conn.execute(
                "INSERT INTO expenses (amount, category, description, date) VALUES (?, ?, ?, ?)",
                (payload.amount, payload.category, payload.description, payload.date.isoformat()),
            )
            row = conn.execute(
                "SELECT * FROM expenses WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return _expense_dict(row)

    @app.get("/expenses", response_model=list[ExpenseOut])
    def list_expenses(
        category: str | None = None,
        month: str | None = Query(default=None, description="Filter by month, YYYY-MM"),
    ):
        query = "SELECT * FROM expenses WHERE 1 = 1"
        params: list = []
        if category:
            query += " AND category = ?"
            params.append(category.strip().lower())
        if month:
            query += " AND substr(date, 1, 7) = ?"
            params.append(month_or_current(month))
        query += " ORDER BY date DESC, id DESC"

        with get_connection(db_path) as conn:
            rows = conn.execute(query, params).fetchall()
        return [_expense_dict(row) for row in rows]

    @app.get("/expenses/{expense_id}", response_model=ExpenseOut)
    def get_expense(expense_id: int):
        with get_connection(db_path) as conn:
            row = conn.execute(
                "SELECT * FROM expenses WHERE id = ?", (expense_id,)
            ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Expense not found")
        return _expense_dict(row)

    @app.put("/expenses/{expense_id}", response_model=ExpenseOut)
    def update_expense(expense_id: int, payload: ExpenseIn):
        with get_connection(db_path) as conn:
            cursor = conn.execute(
                """
                UPDATE expenses
                SET amount = ?, category = ?, description = ?, date = ?
                WHERE id = ?
                """,
                (
                    payload.amount,
                    payload.category,
                    payload.description,
                    payload.date.isoformat(),
                    expense_id,
                ),
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Expense not found")
            row = conn.execute(
                "SELECT * FROM expenses WHERE id = ?", (expense_id,)
            ).fetchone()
        return _expense_dict(row)

    @app.delete("/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_expense(expense_id: int):
        with get_connection(db_path) as conn:
            cursor = conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Expense not found")
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    # ---------- summaries ----------

    @app.get("/summary/categories")
    def category_summary(month: str | None = None):
        """Total spent per category. Pass ?month=YYYY-MM to limit it to one month."""
        query = """
            SELECT category, COUNT(*) AS expense_count, SUM(amount) AS total
            FROM expenses
        """
        params: list = []
        if month:
            query += " WHERE substr(date, 1, 7) = ?"
            params.append(month_or_current(month))
        query += " GROUP BY category ORDER BY total DESC"

        with get_connection(db_path) as conn:
            rows = conn.execute(query, params).fetchall()
        categories = [
            {
                "category": row["category"],
                "expense_count": row["expense_count"],
                "total": round(row["total"], 2),
            }
            for row in rows
        ]
        return {
            "month": month,
            "total_spent": round(sum(item["total"] for item in categories), 2),
            "categories": categories,
        }

    @app.get("/summary/monthly")
    def monthly_summary(month: str | None = None):
        """Total, count, average and top category for one month (default: this month)."""
        month = month_or_current(month)
        with get_connection(db_path) as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS expense_count, COALESCE(SUM(amount), 0) AS total
                FROM expenses WHERE substr(date, 1, 7) = ?
                """,
                (month,),
            ).fetchone()
            top = conn.execute(
                """
                SELECT category, SUM(amount) AS total FROM expenses
                WHERE substr(date, 1, 7) = ?
                GROUP BY category ORDER BY total DESC LIMIT 1
                """,
                (month,),
            ).fetchone()

        count = row["expense_count"]
        total = round(row["total"], 2)
        return {
            "month": month,
            "total_spent": total,
            "expense_count": count,
            "average_expense": round(total / count, 2) if count else 0.0,
            "top_category": (
                {"category": top["category"], "total": round(top["total"], 2)}
                if top
                else None
            ),
        }

    # ---------- budgets ----------

    def budget_with_spending(conn, row) -> dict:
        spent_row = conn.execute(
            """
            SELECT COALESCE(SUM(amount), 0) AS spent FROM expenses
            WHERE category = ? AND substr(date, 1, 7) = ?
            """,
            (row["category"], row["month"]),
        ).fetchone()
        spent = round(spent_row["spent"], 2)
        return {
            "id": row["id"],
            "category": row["category"],
            "month": row["month"],
            "amount": row["amount"],
            "spent": spent,
            "remaining": round(row["amount"] - spent, 2),
        }

    @app.post("/budgets", response_model=BudgetOut, status_code=status.HTTP_201_CREATED)
    def set_budget(payload: BudgetIn):
        """Set a budget. Setting the same category + month again updates it."""
        with get_connection(db_path) as conn:
            conn.execute(
                """
                INSERT INTO budgets (category, month, amount) VALUES (?, ?, ?)
                ON CONFLICT (category, month) DO UPDATE SET amount = excluded.amount
                """,
                (payload.category, payload.month, payload.amount),
            )
            row = conn.execute(
                "SELECT * FROM budgets WHERE category = ? AND month = ?",
                (payload.category, payload.month),
            ).fetchone()
            return budget_with_spending(conn, row)

    @app.get("/budgets", response_model=list[BudgetOut])
    def list_budgets(month: str | None = None):
        month = month_or_current(month)
        with get_connection(db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM budgets WHERE month = ? ORDER BY category", (month,)
            ).fetchall()
            return [budget_with_spending(conn, row) for row in rows]

    @app.get("/budget-alerts")
    def budget_alerts(
        month: str | None = None,
        threshold: float = Query(default=80, gt=0, le=100),
    ):
        """Warn about categories that have crossed `threshold`% of their budget."""
        month = month_or_current(month)
        alerts = []
        with get_connection(db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM budgets WHERE month = ? ORDER BY category", (month,)
            ).fetchall()
            for row in rows:
                budget = budget_with_spending(conn, row)
                percent_used = round(budget["spent"] / budget["amount"] * 100, 2)
                if percent_used >= threshold:
                    alerts.append(
                        {
                            "category": budget["category"],
                            "month": month,
                            "budget": budget["amount"],
                            "spent": budget["spent"],
                            "remaining": budget["remaining"],
                            "percent_used": percent_used,
                            "level": "exceeded" if percent_used >= 100 else "warning",
                            "message": (
                                f"You have used {percent_used}% of your "
                                f"{budget['category']} budget for {month}."
                            ),
                        }
                    )
        return {"month": month, "threshold_percent": threshold, "alerts": alerts}

    return app


app = create_app()
