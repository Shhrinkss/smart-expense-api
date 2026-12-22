# Smart Expense API

A small expense tracker API built with FastAPI and SQLite. I made this
project to practise building a proper REST API in Python — routes,
validation, status codes, and storing data in a real database instead
of a list in memory.

You can add expenses, filter them by category or month, see monthly
summaries, set a monthly budget for a category, and get a warning when
your spending crosses a percentage of that budget.

## Features

- Create, read, update and delete expenses (amount, category,
  description, date)
- List expenses with optional category and month filters
- Category-wise summary of total spending
- Monthly summary: total spent, number of expenses, average expense,
  and the top category
- Set a monthly budget per category (setting it again updates it)
- Budget alerts when spending crosses 80% of a budget by default
  (the percentage can be changed), with a stronger `exceeded` level
  at 100% and above
- Input validation with pydantic, so bad amounts or dates are
  rejected with a clear `422` response instead of being saved

## Tech stack

- Python 3.10+
- FastAPI for the API
- SQLite through Python's built-in `sqlite3` module (no ORM — I wanted
  to write the SQL myself while learning)
- pydantic for request/response validation
- pytest + FastAPI's TestClient for tests

## Setup

```bash
git clone https://github.com/Shhrinkss/smart-expense-api.git
cd smart-expense-api
python -m venv .venv
source .venv/bin/activate        # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Running the API

```bash
uvicorn src.main:app --reload
```

Then open http://127.0.0.1:8000/docs in your browser — FastAPI gives a
page where you can try every endpoint without writing any code.

Expenses are saved in a local `expenses.db` SQLite file. If you want
the database somewhere else, set the `EXPENSE_DB_PATH` environment
variable before starting the server.

## Example requests

Add an expense:

```bash
curl -X POST http://127.0.0.1:8000/expenses \
  -H "Content-Type: application/json" \
  -d '{"amount": 250, "category": "food", "description": "Lunch", "date": "2026-12-05"}'
```

List expenses for one month and category:

```bash
curl "http://127.0.0.1:8000/expenses?category=food&month=2026-12"
```

Monthly summary:

```bash
curl "http://127.0.0.1:8000/summary/monthly?month=2026-12"
```

Set a budget and check for alerts:

```bash
curl -X POST http://127.0.0.1:8000/budgets \
  -H "Content-Type: application/json" \
  -d '{"category": "food", "month": "2026-12", "amount": 5000}'

curl "http://127.0.0.1:8000/budget-alerts?month=2026-12"
```

## API endpoints

| Method | Endpoint | What it does |
| --- | --- | --- |
| GET | `/` | Check the API is running |
| POST | `/expenses` | Add an expense |
| GET | `/expenses` | List expenses (`?category=` and `?month=YYYY-MM` filters) |
| GET | `/expenses/{id}` | Get one expense |
| PUT | `/expenses/{id}` | Update an expense |
| DELETE | `/expenses/{id}` | Delete an expense |
| GET | `/summary/categories` | Total spent per category |
| GET | `/summary/monthly` | Summary for one month |
| POST | `/budgets` | Set/update a category budget for a month |
| GET | `/budgets` | List budgets with spent and remaining amounts |
| GET | `/budget-alerts` | Categories close to or over budget (`?threshold=` to change the warning %) |

## Running the tests

```bash
python -m pytest
```

The tests use a temporary database, so they never touch your real
`expenses.db`.

## Project structure

```text
smart-expense-api/
├── src/
│   ├── main.py       # FastAPI app and all the routes
│   ├── database.py   # SQLite connection and table setup
│   └── schemas.py    # pydantic request/response models
├── tests/
│   └── test_api.py   # API tests using TestClient
├── requirements.txt
└── README.md
```

## What I learned

Writing the SQL by hand helped me understand what an ORM normally does
for you. I also learned how much validation pydantic handles on its
own, and why returning the right status code (201 for created, 404
for not found, 422 for invalid input) makes an API easier to use.

## Author

**Rinku Kumawat** — second-year BCA student at Avantika University,
Ujjain, learning Python and data analytics.
GitHub: [@Shhrinkss](https://github.com/Shhrinkss)

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).
