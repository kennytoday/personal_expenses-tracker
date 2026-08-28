# Personal Expense Tracker

A simple command-line tool for tracking personal income and expenses. Log transactions, set monthly category budgets, review summaries, and export your data to CSV.

No third-party packages. Python 3.9+ and the standard library are enough.

## Requirements

- Python 3.9 or newer
- Nothing else to install

## Quick start

```bash
python expense_tracker.py
```

On first run the app creates `expense_tracker.db` in the same folder as the script. That file holds all of your data.

On macOS or Linux you can also make it executable:

```bash
chmod +x expense_tracker.py
./expense_tracker.py
```

## Features

- Add income and expenses
- Dashboard with all-time, yearly, and monthly totals
- Spending by category for the current month
- Search and filter by type, category, date range, or keyword
- Monthly report
- Edit or delete a transaction by ID
- Monthly budgets per category, with warnings at 80% and over budget
- Export all transactions to CSV
- Persistent SQLite storage

## Menu

```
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
```

## How to use it

### Add an expense or income

Choose **2** or **3**. You will be asked for:

| Field       | Notes                                              |
|-------------|----------------------------------------------------|
| Date        | Defaults to today. Accepts `YYYY-MM-DD`, `DD-MM-YYYY`, `DD/MM/YYYY`, or `MM/DD/YYYY` |
| Category    | Pick a number from the list, or `0` to type a new one |
| Amount      | Must be greater than 0. `$` and commas are allowed |
| Description | Optional                                           |

Built-in categories: Food, Transport, Housing, Utilities, Health, Entertainment, Shopping, Education, Travel, Salary, Freelance, Other.

### Dashboard

Shows:

- All-time income, expenses, and balance
- This year’s totals
- This month’s totals
- Spending by category this month
- Budget status (OK / WARN / OVER)
- The last 5 transactions

### Search / filter

Leave any field blank to skip it. You can combine type, category, start date, end date, and a keyword in the description.

### Monthly report

Enter a month as `YYYY-MM` (for example `2026-08`). You get every transaction in that month plus a category breakdown.

### Budgets

Set a monthly limit for any category. When you add an expense:

- At 80% of the limit you get a warning and the remaining amount
- Over the limit you get an over-budget warning

The dashboard also shows spent vs limit for every budget.

### Export

Writes a CSV file next to the script. Default name:

```text
expenses_YYYY-MM-DD.csv
```

Columns: `id`, `date`, `type`, `category`, `amount`, `description`, `created_at`.

## Data files

| File                  | Purpose                                      |
|-----------------------|----------------------------------------------|
| `expense_tracker.py`  | The application                              |
| `expense_tracker.db`  | SQLite database (created automatically)      |
| `expenses_*.csv`      | Optional exports you create from the menu    |

Keep a copy of `expense_tracker.db` if you want a backup. Deleting that file resets the tracker.

## Database schema

**transactions**

| Column       | Type    | Notes                                      |
|--------------|---------|--------------------------------------------|
| id           | integer | Auto-increment primary key                 |
| date         | text    | ISO date `YYYY-MM-DD`                      |
| type         | text    | `income` or `expense`                      |
| category     | text    | Category name                              |
| amount       | real    | Must be greater than 0                     |
| description  | text    | Free text                                  |
| created_at   | text    | UTC timestamp when the row was inserted    |

**budgets**

| Column         | Type    | Notes                         |
|----------------|---------|-------------------------------|
| category       | text    | Primary key                   |
| monthly_limit  | real    | Must be 0 or greater          |

## Tips

- Amounts are stored with two decimal places and printed as `$1,234.56`.
- Balance is income minus expenses for the selected period.
- Delete asks you to type `YES` so you do not remove a row by accident.
- Edit a transaction by ID; leave a field blank to keep the current value.
- You can run the tracker from any folder. The database always sits next to the `.py` file, not in your current working directory.

## Example session

```text
Choose an option [ ]: 2
Date (YYYY-MM-DD) [2026-08-28]:
Choose category number (or type a name): 1
Amount: 42.50
Description [ ]: Groceries

Saved expense: $42.50 in Food on 2026-08-28.
```

## License

Use and modify freely for personal projects.
