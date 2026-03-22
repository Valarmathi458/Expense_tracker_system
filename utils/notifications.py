from datetime import datetime, timezone

from sqlalchemy import extract, func

from extensions import db
from models import Budget, Expense, Notification


def _budget_created_cutoff(budget):
    return budget.created_at or datetime(budget.year, budget.month, 1, tzinfo=timezone.utc)


def _budget_spent_total(user_id, budget):
    return db.session.query(func.sum(Expense.amount)).filter(
        Expense.user_id == user_id,
        Expense.is_deleted.is_(False),
        Expense.category == budget.category,
        extract("year", Expense.date) == budget.year,
        extract("month", Expense.date) == budget.month,
        Expense.created_at >= _budget_created_cutoff(budget),
    ).scalar() or 0


def _build_expense_budget_message(category, spent, previous_spent, limit):
    """Return the per-expense over-budget message without changing other alert flows."""
    if previous_spent <= limit < spent:
        return f"{category} budget exceeded. Total spent: INR {spent:,.2f}."
    return f"{category} budget already exceeded. Total spent: INR {spent:,.2f}."


def fire_budget_alerts(user_id, year, month, category=None, source="system"):
    """Create budget notifications while allowing per-expense over-budget alerts."""
    month_start = datetime(year, month, 1, tzinfo=timezone.utc)
    if month == 12:
        month_end = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
    else:
        month_end = datetime(year, month + 1, 1, 1, tzinfo=timezone.utc)

    budgets_query = Budget.query.filter_by(user_id=user_id, year=year, month=month, is_deleted=False)
    if category:
        budgets_query = budgets_query.filter_by(category=category)
    budgets = budgets_query.all()

    for budget in budgets:
        spent = _budget_spent_total(user_id, budget)

        pct = (spent / budget.monthly_limit * 100) if budget.monthly_limit else 0
        over_amount = max(spent - budget.monthly_limit, 0)
        is_over_budget = spent > budget.monthly_limit

        if is_over_budget and source == "expense":
            latest_expense = (
                Expense.query.filter(
                    Expense.user_id == user_id,
                    Expense.is_deleted.is_(False),
                    Expense.category == budget.category,
                    extract("year", Expense.date) == year,
                    extract("month", Expense.date) == month,
                    Expense.created_at >= _budget_created_cutoff(budget),
                )
                .order_by(Expense.created_at.desc(), Expense.id.desc())
                .first()
            )
            if not latest_expense:
                continue
            latest_amount = float(latest_expense.amount or 0)
            previous_spent = max(spent - latest_amount, 0)

            db.session.add(Notification(
                user_id=user_id,
                message=_build_expense_budget_message(
                    budget.category,
                    spent,
                    previous_spent,
                    budget.monthly_limit,
                ),
                type="danger",
            ))
            continue

        warn_prefix = f"Budget warning for {budget.category} category"
        exceed_prefix = f"Budget exceeded for {budget.category} category"

        already_warned = (
            Notification.query
            .filter(Notification.user_id == user_id)
            .filter(Notification.created_at >= month_start, Notification.created_at < month_end)
            .filter(Notification.message.like(warn_prefix + "%"))
            .first() is not None
        )
        already_exceeded = (
            Notification.query
            .filter(Notification.user_id == user_id)
            .filter(Notification.created_at >= month_start, Notification.created_at < month_end)
            .filter(Notification.message.like(exceed_prefix + "%"))
            .first() is not None
        )

        if is_over_budget:
            if not already_exceeded:
                db.session.add(Notification(
                    user_id=user_id,
                    message=f"Budget exceeded for {budget.category} category by INR {over_amount:,.2f}.",
                    type="danger",
                ))
        elif pct >= 80:
            if not already_warned and not already_exceeded:
                db.session.add(Notification(
                    user_id=user_id,
                    message=f"Budget warning for {budget.category} category ({pct:.0f}% used).",
                    type="warning",
                ))

    db.session.commit()
