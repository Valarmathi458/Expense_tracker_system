"""
routes/dashboard.py — Main Dashboard
======================================
Shows: monthly summary cards, expense/income category charts,
recent transactions, and fires budget notifications.
"""

from flask import Blueprint, render_template
from flask_login import login_required, current_user
from extensions import db
from models import Expense, Income, Notification
from datetime import datetime, timezone
from sqlalchemy import func, extract
import calendar

dashboard_bp = Blueprint("dashboard", __name__)


def _monthly_totals(user_id, year, month):
    exp = db.session.query(func.sum(Expense.amount)).filter(
        Expense.user_id == user_id,
        Expense.is_deleted.is_(False),
        extract("year",  Expense.date) == year,
        extract("month", Expense.date) == month,
    ).scalar() or 0

    inc = db.session.query(func.sum(Income.amount)).filter(
        Income.user_id == user_id,
        Income.is_deleted.is_(False),
        extract("year",  Income.date) == year,
        extract("month", Income.date) == month,
    ).scalar() or 0

    return round(exp, 2), round(inc, 2)

@dashboard_bp.route("/dashboard")
@login_required
def index():
    now   = datetime.now(timezone.utc)
    year  = now.year
    month = now.month

    exp_total, inc_total = _monthly_totals(current_user.id, year, month)
    net = round(inc_total - exp_total, 2)

    # Category breakdown across the user's recorded history.
    # KPI totals remain month-scoped; category charts use all recorded data.
    expense_cat_rows = db.session.query(
        Expense.category, func.sum(Expense.amount)
    ).filter(
        Expense.user_id == current_user.id,
        Expense.is_deleted.is_(False),
    ).group_by(Expense.category).order_by(func.sum(Expense.amount).desc(), Expense.category.asc()).all()
    expense_category_labels = [category for category, _ in expense_cat_rows if category]
    expense_category_values = [float(amount or 0) for category, amount in expense_cat_rows if category]

    income_cat_rows = db.session.query(
        Income.category, func.sum(Income.amount)
    ).filter(
        Income.user_id == current_user.id,
        Income.is_deleted.is_(False),
    ).group_by(Income.category).order_by(func.sum(Income.amount).desc(), Income.category.asc()).all()
    income_category_labels = [category for category, _ in income_cat_rows if category]
    income_category_values = [float(amount or 0) for category, amount in income_cat_rows if category]

    recent_expenses = (Expense.query
                       .filter_by(user_id=current_user.id, is_deleted=False)
                       .order_by(Expense.date.desc()).limit(6).all())
    recent_income   = (Income.query
                       .filter_by(user_id=current_user.id, is_deleted=False)
                       .order_by(Income.date.desc()).limit(6).all())

    notifications = (Notification.query
                     .filter_by(user_id=current_user.id, is_read=False)
                     .order_by(Notification.created_at.desc()).limit(10).all())

    return render_template("dashboard.html",
        exp_total=exp_total, inc_total=inc_total, net=net,
        recent_expenses=recent_expenses, recent_income=recent_income,
        expense_cat_labels=expense_category_labels,
        expense_cat_values=expense_category_values,
        income_cat_labels=income_category_labels,
        income_cat_values=income_category_values,
        notifications=notifications,
        month_name=calendar.month_name[month], year=year,
    )
