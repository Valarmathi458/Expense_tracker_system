"""routes/reports.py — Daily / Weekly / Monthly / Yearly analytics"""

from flask import Blueprint, render_template, request
from flask_login import login_required, current_user
from extensions import db
from models import Expense, Income
from datetime import datetime, timedelta, date, timezone
from sqlalchemy import func, extract
import calendar

reports_bp = Blueprint("reports", __name__)

def _safe_int(value, default):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _category_rows(model, user_id, year=None, month=None, week_start=None):
    q = db.session.query(model.category, func.sum(model.amount)).filter(
        model.user_id == user_id,
        model.is_deleted.is_(False),
    )
    if year and month:
        q = q.filter(extract("year", model.date) == year, extract("month", model.date) == month)
    elif year:
        q = q.filter(extract("year", model.date) == year)
    elif week_start:
        q = q.filter(model.date >= week_start, model.date <= week_start + timedelta(days=6))
    return (
        q.group_by(model.category)
         .order_by(func.sum(model.amount).desc(), model.category.asc())
         .all()
    )


def _category_series(model, user_id, year=None, month=None, week_start=None):
    rows = _category_rows(model, user_id, year=year, month=month, week_start=week_start)
    labels = [category for category, _ in rows if category]
    values = [float(amount or 0) for category, amount in rows if category]
    return labels, values


@reports_bp.route("/reports")
@login_required
def index():
    now         = datetime.utcnow()
    report_type = request.args.get("type", "monthly")
    year        = _safe_int(request.args.get("year"),  now.year)
    month       = _safe_int(request.args.get("month"), now.month)
    day         = _safe_int(request.args.get("day"),   now.day)
    selected_date_raw = request.args.get("date", "")
    month = max(1, min(12, month))
    day = max(1, min(31, day))

    if report_type == "daily":
        try:
            selected_date = datetime.strptime(selected_date_raw, "%Y-%m-%d").date() if selected_date_raw else date.today()
        except ValueError:
            selected_date = date.today()

        expense_cat_labels, expense_cat_values = _category_series(
            Expense, current_user.id, year=selected_date.year, month=selected_date.month
        )
        income_cat_labels, income_cat_values = _category_series(
            Income, current_user.id, year=selected_date.year, month=selected_date.month
        )

        day_expense_rows = db.session.query(
            Expense.category, func.sum(Expense.amount)
        ).filter(
            Expense.user_id == current_user.id,
            Expense.is_deleted.is_(False),
            Expense.date == selected_date,
        ).group_by(Expense.category).order_by(func.sum(Expense.amount).desc(), Expense.category.asc()).all()
        expense_cat_labels = [category for category, _ in day_expense_rows if category]
        expense_cat_values = [float(amount or 0) for category, amount in day_expense_rows if category]

        day_income_rows = db.session.query(
            Income.category, func.sum(Income.amount)
        ).filter(
            Income.user_id == current_user.id,
            Income.is_deleted.is_(False),
            Income.date == selected_date,
        ).group_by(Income.category).order_by(func.sum(Income.amount).desc(), Income.category.asc()).all()
        income_cat_labels = [category for category, _ in day_income_rows if category]
        income_cat_values = [float(amount or 0) for category, amount in day_income_rows if category]

        total_exp = sum(expense_cat_values)
        total_inc = sum(income_cat_values)

        return render_template("reports/daily.html",
            selected_date=selected_date,
            expense_cat_labels=expense_cat_labels, expense_cat_values=expense_cat_values,
            income_cat_labels=income_cat_labels, income_cat_values=income_cat_values,
            total_exp=round(total_exp, 2), total_inc=round(total_inc, 2),
        )

    if report_type == "weekly":
        try:
            target_date = date(year, month, day)
        except ValueError:
            target_date = date.today()
        
        week_start = target_date - timedelta(days=target_date.weekday())
        expense_cat_labels, expense_cat_values = _category_series(Expense, current_user.id, week_start=week_start)
        income_cat_labels, income_cat_values = _category_series(Income, current_user.id, week_start=week_start)
        total_exp  = sum(expense_cat_values)
        total_inc  = db.session.query(func.sum(Income.amount)).filter(
            Income.user_id == current_user.id,
            Income.is_deleted.is_(False),
            Income.date >= week_start, Income.date <= week_start + timedelta(days=6),
        ).scalar() or 0

        return render_template("reports/weekly.html",
            expense_cat_labels=expense_cat_labels, expense_cat_values=expense_cat_values,
            income_cat_labels=income_cat_labels, income_cat_values=income_cat_values,
            total_exp=round(total_exp, 2), total_inc=round(total_inc, 2),
            week_start=week_start, year=year, month=month, day=day,
            calendar=calendar)

    elif report_type == "yearly":
        months_exp, months_inc = [], []
        for m in range(1, 13):
            e = db.session.query(func.sum(Expense.amount)).filter(
                Expense.user_id == current_user.id,
                Expense.is_deleted.is_(False),
                extract("year", Expense.date) == year, extract("month", Expense.date) == m,
            ).scalar() or 0
            i = db.session.query(func.sum(Income.amount)).filter(
                Income.user_id == current_user.id,
                Income.is_deleted.is_(False),
                extract("year", Income.date) == year, extract("month", Income.date) == m,
            ).scalar() or 0
            months_exp.append(round(e, 2))
            months_inc.append(round(i, 2))

        expense_cat_labels, expense_cat_values = _category_series(Expense, current_user.id, year=year)
        income_cat_labels, income_cat_values = _category_series(Income, current_user.id, year=year)
        return render_template("reports/yearly.html",
            year=year,
            months_labels=[calendar.month_abbr[m] for m in range(1, 13)],
            months_exp=months_exp, months_inc=months_inc,
            expense_cat_labels=expense_cat_labels, expense_cat_values=expense_cat_values,
            income_cat_labels=income_cat_labels, income_cat_values=income_cat_values,
            total_exp=round(sum(months_exp), 2), total_inc=round(sum(months_inc), 2),
            calendar=calendar)

    else:  # monthly
        expense_cat_labels, expense_cat_values = _category_series(Expense, current_user.id, year=year, month=month)
        income_cat_labels, income_cat_values = _category_series(Income, current_user.id, year=year, month=month)
        total_exp = sum(expense_cat_values)
        total_inc = db.session.query(func.sum(Income.amount)).filter(
            Income.user_id == current_user.id,
            Income.is_deleted.is_(False),
            extract("year", Income.date) == year, extract("month", Income.date) == month,
        ).scalar() or 0

        return render_template("reports/monthly.html",
            year=year, month=month, month_name=calendar.month_name[month],
            expense_cat_labels=expense_cat_labels, expense_cat_values=expense_cat_values,
            income_cat_labels=income_cat_labels, income_cat_values=income_cat_values,
            total_exp=round(total_exp, 2), total_inc=round(total_inc, 2),
            calendar=calendar)
