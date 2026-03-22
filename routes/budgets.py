"""routes/budgets.py — Budget management"""

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from extensions import db
from models import Budget, Expense
from utils.categories import dropdown_categories
from utils.notifications import fire_budget_alerts
from datetime import datetime, timedelta, timezone
from sqlalchemy import func, extract

budgets_bp = Blueprint("budgets", __name__)


def _budget_expense_total(user_id: int, budget: Budget):
    created_at = budget.created_at or datetime(budget.year, budget.month, 1, tzinfo=timezone.utc)
    return db.session.query(func.sum(Expense.amount)).filter(
        Expense.user_id == user_id,
        Expense.is_deleted.is_(False),
        Expense.category == budget.category,
        extract("year", Expense.date) == budget.year,
        extract("month", Expense.date) == budget.month,
        Expense.created_at >= created_at,
    ).scalar() or 0


def _purge_expired_deleted_budgets(user_id: int, now: datetime) -> None:
    cutoff = now - timedelta(days=30)
    expired = (Budget.query
        .filter(
            Budget.user_id == user_id,
            Budget.is_deleted.is_(True),
            Budget.deleted_at.isnot(None),
            Budget.deleted_at <= cutoff,
        )
        .all())
    if not expired:
        return
    for budget in expired:
        db.session.delete(budget)
    db.session.commit()

def _safe_int(value, default):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


@budgets_bp.route("/budgets")
@login_required
def list_budgets():
    now   = datetime.now(timezone.utc)
    _purge_expired_deleted_budgets(current_user.id, now)
    year  = _safe_int(request.args.get("year"),  now.year)
    month = _safe_int(request.args.get("month"), now.month)
    month = max(1, min(12, month))
    q     = request.args.get("q", "")
    category = request.args.get("category", "")
    min_limit = request.args.get("min_limit", "")
    max_limit = request.args.get("max_limit", "")

    query = Budget.query.filter_by(user_id=current_user.id, year=year, month=month, is_deleted=False)
    if q:
        query = query.filter(Budget.category.ilike(f"%{q}%"))
    if category:
        query = query.filter_by(category=category)
    
    if min_limit:
        try:
            query = query.filter(Budget.monthly_limit >= float(min_limit))
        except ValueError:
            pass
    if max_limit:
        try:
            query = query.filter(Budget.monthly_limit <= float(max_limit))
        except ValueError:
            pass

    budgets = query.all()
    deleted_budgets = (Budget.query
        .filter_by(user_id=current_user.id, is_deleted=True)
        .order_by(Budget.deleted_at.desc(), Budget.year.desc(), Budget.month.desc())
        .all())

    filters = dict(q=q, category=category, min_limit=min_limit, max_limit=max_limit)
    duplicate_conflict = None
    duplicate_category = request.args.get("duplicate_category", "").strip()
    duplicate_limit_raw = request.args.get("duplicate_limit", "").strip()
    if duplicate_category and duplicate_limit_raw:
        try:
            duplicate_limit = float(duplicate_limit_raw)
            conflict_existing = Budget.query.filter_by(
                user_id=current_user.id,
                category=duplicate_category,
                month=month,
                year=year,
                is_deleted=False,
            ).first()
            if conflict_existing:
                duplicate_conflict = {
                    "category": duplicate_category,
                    "new_limit": duplicate_limit,
                    "existing_limit": float(conflict_existing.monthly_limit or 0),
                }
        except ValueError:
            duplicate_conflict = None

    data = []
    for b in budgets:
        spent = _budget_expense_total(current_user.id, b)

        pct_used = round(spent / b.monthly_limit * 100, 1) if b.monthly_limit else 0
        pct_fill = min(max(pct_used, 0), 100)
        data.append({
            "budget":    b,
            "spent":     round(spent, 2),
            "remaining": round(max(b.monthly_limit - spent, 0), 2),
            "pct_used":  pct_used,
            "pct_fill":  pct_fill,
            "over":      spent > b.monthly_limit,
        })

    budget_categories = dropdown_categories(current_user.id, "expense", extra_names=[category] if category else None)

    return render_template("budgets/list.html",
        budget_data=data, categories=budget_categories,
        year=year, month=month, now=now, filters=filters, deleted_budgets=deleted_budgets,
        duplicate_conflict=duplicate_conflict)



@budgets_bp.route("/budgets/set", methods=["POST"])
@login_required
def set_budget():
    category = request.form["category"]
    limit    = float(request.form["limit"])
    month    = int(request.form["month"])
    year     = int(request.form["year"])
    duplicate_action = (request.form.get("duplicate_action") or "").strip().lower()

    existing = Budget.query.filter_by(
        user_id=current_user.id, category=category, month=month, year=year, is_deleted=False
    ).first()

    if existing and duplicate_action not in ("update", "increase", "cancel"):
        flash("A budget already exists for this category.", "warning")
        return redirect(url_for(
            "budgets.list_budgets",
            year=year,
            month=month,
            duplicate_category=category,
            duplicate_limit=f"{limit:.2f}",
        ))

    if existing and duplicate_action == "cancel":
        flash("No changes made to the budget.", "info")
        return redirect(url_for("budgets.list_budgets", year=year, month=month))

    if existing:
        if duplicate_action == "increase":
            existing.monthly_limit = float(existing.monthly_limit or 0) + limit
        else:
            existing.monthly_limit = limit
        existing.updated_at = datetime.now(timezone.utc)
    else:
        db.session.add(Budget(
            user_id=current_user.id, category=category,
            monthly_limit=limit, month=month, year=year,
        ))
    db.session.commit()
    fire_budget_alerts(current_user.id, year, month, category)
    if existing and duplicate_action == "increase":
        flash(f"Budget for {category} increased by ₹{limit:,.2f}.", "success")
    elif existing and duplicate_action == "update":
        flash(f"Budget for {category} updated to ₹{limit:,.2f}.", "success")
    else:
        flash(f"Budget for {category} set to ₹{limit:,.2f}.", "success")
    return redirect(url_for("budgets.list_budgets", year=year, month=month))


@budgets_bp.route("/budgets/delete/<int:bid>", methods=["POST"])
@login_required
def delete_budget(bid):
    b = Budget.query.filter_by(id=bid, user_id=current_user.id, is_deleted=False).first_or_404()
    b.is_deleted = True
    b.deleted_at = datetime.now(timezone.utc)
    db.session.commit()
    flash("Budget removed.", "info")
    return redirect(url_for("budgets.list_budgets"))


@budgets_bp.route("/budgets/restore/<int:bid>", methods=["POST"])
@login_required
def restore_budget(bid):
    b = Budget.query.filter_by(id=bid, user_id=current_user.id, is_deleted=True).first_or_404()
    b.is_deleted = False
    b.deleted_at = None
    db.session.commit()
    flash("Budget restored.", "success")
    return redirect(url_for("budgets.list_budgets", year=b.year, month=b.month))
