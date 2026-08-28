#!/usr/bin/env python3
"""
Personal Expense Tracker
========================
A command-line app to log income and expenses, set category budgets,
review summaries, and export data. Uses only the Python standard library.

Usage:
    python expense_tracker.py

Data is saved next to this script in expense_tracker.db
"""

from __future__ import annotations

import csv
import os
import sqlite3
import sys
from datetime import date, datetime
from typing import Optional


DB_NAME = "expense_tracker.db"
DEFAULT_CATEGORIES = [
    "Food",
    "Transport",
    "Housing",
    "Utilities",
    "Health",
    "Entertainment",
    "Shopping",
    "Education",
    "Travel",
    "Salary",
    "Freelance",
    "Other",
]


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

def db_path() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), DB_NAME)


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS transactions (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                date        TEXT    NOT NULL,
                type        TEXT    NOT NULL CHECK (type IN ('income', 'expense')),
                category    TEXT    NOT NULL,
                amount      REAL    NOT NULL CHECK (amount > 0),
                description TEXT    NOT NULL DEFAULT '',
                created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS budgets (
                category    TEXT PRIMARY KEY,
                monthly_limit REAL NOT NULL CHECK (monthly_limit >= 0)
            );

            CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions(date);
            CREATE INDEX IF NOT EXISTS idx_tx_type ON transactions(type);
            CREATE INDEX IF NOT EXISTS idx_tx_category ON transactions(category);
            """
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def money(value: float) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.2f}"


def parse_date(text: str) -> Optional[str]:
    text = text.strip()
    if not text:
        return date.today().isoformat()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def parse_amount(text: str) -> Optional[float]:
    try:
        amount = float(text.strip().replace(",", "").replace("$", ""))
        if amount <= 0:
            return None
        return round(amount, 2)
    except ValueError:
        return None


def ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    value = input(f"{prompt}{suffix}: ").strip()
    return value if value else default


def pause() -> None:
    input("\nPress Enter to continue...")


def print_header(title: str) -> None:
    width = 72
    print("\n" + "=" * width)
    print(title.center(width))
    print("=" * width)


def print_table(headers: list[str], rows: list[list[str]], aligns: Optional[list[str]] = None) -> None:
    if not rows:
        print("  (no records)")
        return
    aligns = aligns or ["l"] * len(headers)
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(str(cell)))

    def fmt_cell(i: int, cell: str) -> str:
        w = widths[i]
        return str(cell).rjust(w) if aligns[i] == "r" else str(cell).ljust(w)

    sep = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    print(sep)
    print("| " + " | ".join(fmt_cell(i, h) for i, h in enumerate(headers)) + " |")
    print(sep)
    for row in rows:
        print("| " + " | ".join(fmt_cell(i, cell) for i, cell in enumerate(row)) + " |")
    print(sep)


def existing_categories() -> list[str]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT DISTINCT category FROM transactions ORDER BY category"
        ).fetchall()
    used = [r["category"] for r in rows]
    merged = list(dict.fromkeys(DEFAULT_CATEGORIES + used))
    return merged


def pick_category(allow_custom: bool = True) -> Optional[str]:
    cats = existing_categories()
    print("\nCategories:")
    for i, name in enumerate(cats, 1):
        print(f"  {i:2}. {name}")
    if allow_custom:
        print("   0. Type a new category")
    choice = ask("Choose category number (or type a name)")
    if not choice:
        return None
    if choice.isdigit():
        n = int(choice)
        if allow_custom and n == 0:
            custom = ask("New category name")
            return custom.strip().title() if custom.strip() else None
        if 1 <= n <= len(cats):
            return cats[n - 1]
        print("Invalid number.")
        return None
    return choice.strip().title()


# ---------------------------------------------------------------------------
# Core actions
# ---------------------------------------------------------------------------

def add_transaction(tx_type: str) -> None:
    print_header(f"Add {tx_type.title()}")
    raw_date = ask("Date (YYYY-MM-DD)", date.today().isoformat())
    parsed = parse_date(raw_date)
    if not parsed:
        print("Invalid date. Use YYYY-MM-DD.")
        return

    category = pick_category()
    if not category:
        print("Cancelled — no category.")
        return

    amount = parse_amount(ask("Amount"))
    if amount is None:
        print("Invalid amount. Enter a number greater than 0.")
        return

    description = ask("Description", "")

    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO transactions (date, type, category, amount, description)
            VALUES (?, ?, ?, ?, ?)
            """,
            (parsed, tx_type, category, amount, description),
        )
    print(f"\nSaved {tx_type}: {money(amount)} in {category} on {parsed}.")

    if tx_type == "expense":
        warn_budget(category, parsed[:7])


def warn_budget(category: str, year_month: str) -> None:
    with get_conn() as conn:
        budget = conn.execute(
            "SELECT monthly_limit FROM budgets WHERE category = ?", (category,)
        ).fetchone()
        spent = conn.execute(
            """
            SELECT COALESCE(SUM(amount), 0) AS total
            FROM transactions
            WHERE type = 'expense' AND category = ? AND substr(date, 1, 7) = ?
            """,
            (category, year_month),
        ).fetchone()["total"]
    if not budget:
        return
    limit = budget["monthly_limit"]
    if spent > limit:
        print(f"  Warning: {category} is over budget this month "
              f"({money(spent)} / {money(limit)}).")
    elif spent >= limit * 0.8:
        remaining = limit - spent
        print(f"  Note: {category} is at {spent / limit * 100:.0f}% of budget "
              f"({money(remaining)} left).")


def list_transactions(filters: Optional[dict] = None) -> list[sqlite3.Row]:
    filters = filters or {}
    query = "SELECT * FROM transactions WHERE 1=1"
    params: list = []

    if filters.get("type"):
        query += " AND type = ?"
        params.append(filters["type"])
    if filters.get("category"):
        query += " AND LOWER(category) = LOWER(?)"
        params.append(filters["category"])
    if filters.get("start"):
        query += " AND date >= ?"
        params.append(filters["start"])
    if filters.get("end"):
        query += " AND date <= ?"
        params.append(filters["end"])
    if filters.get("keyword"):
        query += " AND LOWER(description) LIKE ?"
        params.append(f"%{filters['keyword'].lower()}%")

    query += " ORDER BY date DESC, id DESC"
    with get_conn() as conn:
        return conn.execute(query, params).fetchall()


def show_transactions(rows: Optional[list[sqlite3.Row]] = None, title: str = "All Transactions") -> None:
    print_header(title)
    rows = rows if rows is not None else list_transactions()
    table_rows = []
    for r in rows:
        sign = "+" if r["type"] == "income" else "-"
        table_rows.append(
            [
                str(r["id"]),
                r["date"],
                r["type"],
                r["category"],
                f"{sign}{money(r['amount'])}",
                r["description"][:32],
            ]
        )
    print_table(
        ["ID", "Date", "Type", "Category", "Amount", "Description"],
        table_rows,
        ["r", "l", "l", "l", "r", "l"],
    )
    income = sum(r["amount"] for r in rows if r["type"] == "income")
    expense = sum(r["amount"] for r in rows if r["type"] == "expense")
    print(f"\n  Income:   {money(income)}")
    print(f"  Expenses: {money(expense)}")
    print(f"  Balance:  {money(income - expense)}")


def edit_transaction() -> None:
    print_header("Edit Transaction")
    raw_id = ask("Transaction ID")
    if not raw_id.isdigit():
        print("ID must be a number.")
        return
    tx_id = int(raw_id)
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,)).fetchone()
    if not row:
        print("No transaction with that ID.")
        return

    print(f"\nCurrent: {row['date']} | {row['type']} | {row['category']} | "
          f"{money(row['amount'])} | {row['description']}")
    print("Leave a field blank to keep the current value.\n")

    new_date = parse_date(ask("Date", row["date"])) or row["date"]
    new_type = ask("Type (income/expense)", row["type"]).lower()
    if new_type not in ("income", "expense"):
        print("Type must be income or expense.")
        return
    new_cat = ask("Category", row["category"]).strip().title() or row["category"]
    amt_raw = ask("Amount", str(row["amount"]))
    new_amt = parse_amount(amt_raw)
    if new_amt is None:
        print("Invalid amount.")
        return
    new_desc = ask("Description", row["description"])

    with get_conn() as conn:
        conn.execute(
            """
            UPDATE transactions
            SET date = ?, type = ?, category = ?, amount = ?, description = ?
            WHERE id = ?
            """,
            (new_date, new_type, new_cat, new_amt, new_desc, tx_id),
        )
    print("Updated.")


def delete_transaction() -> None:
    print_header("Delete Transaction")
    raw_id = ask("Transaction ID")
    if not raw_id.isdigit():
        print("ID must be a number.")
        return
    tx_id = int(raw_id)
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,)).fetchone()
        if not row:
            print("No transaction with that ID.")
            return
        print(f"About to delete: {row['date']} | {row['type']} | {row['category']} | "
              f"{money(row['amount'])} | {row['description']}")
        confirm = ask("Type YES to confirm").upper()
        if confirm != "YES":
            print("Cancelled.")
            return
        conn.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
    print("Deleted.")


def search_transactions() -> None:
    print_header("Search / Filter")
    print("Leave a field blank to skip it.\n")
    tx_type = ask("Type (income/expense)").lower()
    if tx_type and tx_type not in ("income", "expense"):
        print("Type must be income or expense (or blank).")
        return
    category = ask("Category")
    start = ask("Start date (YYYY-MM-DD)")
    end = ask("End date (YYYY-MM-DD)")
    keyword = ask("Keyword in description")

    filters = {}
    if tx_type:
        filters["type"] = tx_type
    if category:
        filters["category"] = category
    if start:
        parsed = parse_date(start)
        if not parsed:
            print("Invalid start date.")
            return
        filters["start"] = parsed
    if end:
        parsed = parse_date(end)
        if not parsed:
            print("Invalid end date.")
            return
        filters["end"] = parsed
    if keyword:
        filters["keyword"] = keyword

    rows = list_transactions(filters)
    show_transactions(rows, title="Search Results")


def dashboard() -> None:
    print_header("Dashboard")
    today = date.today()
    month = today.strftime("%Y-%m")
    year = today.strftime("%Y")

    with get_conn() as conn:
        totals = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN type = 'income'  THEN amount END), 0) AS income,
                COALESCE(SUM(CASE WHEN type = 'expense' THEN amount END), 0) AS expense
            FROM transactions
            """
        ).fetchone()
        month_totals = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN type = 'income'  THEN amount END), 0) AS income,
                COALESCE(SUM(CASE WHEN type = 'expense' THEN amount END), 0) AS expense
            FROM transactions
            WHERE substr(date, 1, 7) = ?
            """,
            (month,),
        ).fetchone()
        year_totals = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN type = 'income'  THEN amount END), 0) AS income,
                COALESCE(SUM(CASE WHEN type = 'expense' THEN amount END), 0) AS expense
            FROM transactions
            WHERE substr(date, 1, 4) = ?
            """,
            (year,),
        ).fetchone()
        by_cat = conn.execute(
            """
            SELECT category, SUM(amount) AS total
            FROM transactions
            WHERE type = 'expense' AND substr(date, 1, 7) = ?
            GROUP BY category
            ORDER BY total DESC
            """,
            (month,),
        ).fetchall()
        recent = conn.execute(
            "SELECT * FROM transactions ORDER BY date DESC, id DESC LIMIT 5"
        ).fetchall()
        budgets = conn.execute("SELECT category, monthly_limit FROM budgets").fetchall()
        spent_by_cat = {
            r["category"]: r["total"]
            for r in conn.execute(
                """
                SELECT category, SUM(amount) AS total
                FROM transactions
                WHERE type = 'expense' AND substr(date, 1, 7) = ?
                GROUP BY category
                """,
                (month,),
            ).fetchall()
        }

    print(f"\n  All time")
    print(f"    Income:   {money(totals['income'])}")
    print(f"    Expenses: {money(totals['expense'])}")
    print(f"    Balance:  {money(totals['income'] - totals['expense'])}")

    print(f"\n  This year ({year})")
    print(f"    Income:   {money(year_totals['income'])}")
    print(f"    Expenses: {money(year_totals['expense'])}")
    print(f"    Balance:  {money(year_totals['income'] - year_totals['expense'])}")

    print(f"\n  This month ({month})")
    print(f"    Income:   {money(month_totals['income'])}")
    print(f"    Expenses: {money(month_totals['expense'])}")
    print(f"    Balance:  {money(month_totals['income'] - month_totals['expense'])}")

    print("\n  Spending by category this month")
    cat_rows = [
        [r["category"], money(r["total"])]
        for r in by_cat
    ]
    print_table(["Category", "Spent"], cat_rows, ["l", "r"])

    if budgets:
        print("\n  Budget status this month")
        budget_rows = []
        for b in budgets:
            spent = spent_by_cat.get(b["category"], 0.0)
            limit = b["monthly_limit"]
            pct = (spent / limit * 100) if limit else 0
            status = "OVER" if spent > limit else ("WARN" if pct >= 80 else "OK")
            budget_rows.append(
                [b["category"], money(spent), money(limit), f"{pct:.0f}%", status]
            )
        print_table(
            ["Category", "Spent", "Limit", "%", "Status"],
            budget_rows,
            ["l", "r", "r", "r", "l"],
        )

    print("\n  Last 5 transactions")
    show_mini(recent)


def show_mini(rows: list[sqlite3.Row]) -> None:
    table_rows = []
    for r in rows:
        sign = "+" if r["type"] == "income" else "-"
        table_rows.append(
            [str(r["id"]), r["date"], r["category"], f"{sign}{money(r['amount'])}", r["description"][:28]]
        )
    print_table(["ID", "Date", "Category", "Amount", "Description"], table_rows, ["r", "l", "l", "r", "l"])


def monthly_report() -> None:
    print_header("Monthly Report")
    raw = ask("Month (YYYY-MM)", date.today().strftime("%Y-%m"))
    try:
        datetime.strptime(raw, "%Y-%m")
    except ValueError:
        print("Use YYYY-MM, e.g. 2026-08")
        return
    year_month = raw

    rows = list_transactions({"start": f"{year_month}-01", "end": f"{year_month}-31"})
    show_transactions(rows, title=f"Transactions for {year_month}")

    with get_conn() as conn:
        by_cat = conn.execute(
            """
            SELECT category, type, SUM(amount) AS total
            FROM transactions
            WHERE substr(date, 1, 7) = ?
            GROUP BY category, type
            ORDER BY type, total DESC
            """,
            (year_month,),
        ).fetchall()
    print("\n  Breakdown")
    print_table(
        ["Category", "Type", "Total"],
        [[r["category"], r["type"], money(r["total"])] for r in by_cat],
        ["l", "l", "r"],
    )


def manage_budgets() -> None:
    while True:
        print_header("Budgets")
        with get_conn() as conn:
            budgets = conn.execute(
                "SELECT category, monthly_limit FROM budgets ORDER BY category"
            ).fetchall()
        if budgets:
            print_table(
                ["Category", "Monthly limit"],
                [[b["category"], money(b["monthly_limit"])] for b in budgets],
                ["l", "r"],
            )
        else:
            print("  No budgets set yet.")

        print(
            """
  1. Set / update a budget
  2. Remove a budget
  0. Back
"""
        )
        choice = ask("Choice")
        if choice == "0" or choice == "":
            return
        if choice == "1":
            category = pick_category()
            if not category:
                continue
            limit = parse_amount(ask("Monthly limit"))
            if limit is None:
                print("Invalid amount.")
                continue
            with get_conn() as conn:
                conn.execute(
                    """
                    INSERT INTO budgets (category, monthly_limit)
                    VALUES (?, ?)
                    ON CONFLICT(category) DO UPDATE SET monthly_limit = excluded.monthly_limit
                    """,
                    (category, limit),
                )
            print(f"Budget for {category} set to {money(limit)} / month.")
        elif choice == "2":
            category = ask("Category to remove")
            with get_conn() as conn:
                cur = conn.execute("DELETE FROM budgets WHERE LOWER(category) = LOWER(?)", (category,))
            print("Removed." if cur.rowcount else "No budget found for that category.")
        else:
            print("Unknown choice.")


def export_csv() -> None:
    print_header("Export to CSV")
    default_name = f"expenses_{date.today().isoformat()}.csv"
    filename = ask("Filename", default_name)
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)
    rows = list_transactions()
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "date", "type", "category", "amount", "description", "created_at"])
        for r in rows:
            writer.writerow(
                [r["id"], r["date"], r["type"], r["category"], r["amount"], r["description"], r["created_at"]]
            )
    print(f"Exported {len(rows)} rows to {path}")


# ---------------------------------------------------------------------------
# Menu
# ---------------------------------------------------------------------------

MENU = """
  1. Dashboard
  2. Add expense
  3. Add income
  4. View all transactions
  5. Search / filter
  6. Monthly report
  7. Edit transaction
  8. Delete transaction
  9. Budgets
 10. Export CSV
  0. Exit
"""


def main() -> None:
    init_db()
    print_header("Personal Expense Tracker")
    print("  Data file:", db_path())
    while True:
        print(MENU)
        choice = ask("Choose an option")
        try:
            if choice == "1":
                dashboard()
            elif choice == "2":
                add_transaction("expense")
            elif choice == "3":
                add_transaction("income")
            elif choice == "4":
                show_transactions()
            elif choice == "5":
                search_transactions()
            elif choice == "6":
                monthly_report()
            elif choice == "7":
                edit_transaction()
            elif choice == "8":
                delete_transaction()
            elif choice == "9":
                manage_budgets()
            elif choice == "10":
                export_csv()
            elif choice == "0":
                print("\nGoodbye.\n")
                return
            else:
                print("Unknown option. Pick a number from the menu.")
        except KeyboardInterrupt:
            print("\nCancelled.")
        except Exception as exc:
            print(f"Error: {exc}")
        pause()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nGoodbye.\n")
        sys.exit(0)
