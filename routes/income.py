"""routes/income.py — Income CRUD"""

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from extensions import db
from models import Income
from utils.categories import dropdown_categories
from sqlalchemy import func
from datetime import datetime, date, timezone

income_bp = Blueprint("income", __name__)

def _parse_date(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None

def _parse_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


@income_bp.route("/income")
@login_required
def list_income():
    q          = request.args.get("q", "")
    category   = request.args.get("category", "")
    date_from  = request.args.get("date_from", "")
    date_to    = request.args.get("date_to", "")
    amount_min = request.args.get("amount_min", "")
    amount_max = request.args.get("amount_max", "")

    query = Income.query.filter_by(user_id=current_user.id, is_deleted=False)
    if q:          query = query.filter(Income.title.ilike(f"%{q}%"))
    if category:   query = query.filter_by(category=category)
    if date_from:
        df = _parse_date(date_from)
        if df:
            query = query.filter(Income.date >= df)
    if date_to:
        dt = _parse_date(date_to)
        if dt:
            query = query.filter(Income.date <= dt)
    if amount_min is not None and amount_min != "":
        min_val = _parse_float(amount_min)
        if min_val is not None:
            query = query.filter(Income.amount >= min_val)
    if amount_max is not None and amount_max != "":
        max_val = _parse_float(amount_max)
        if max_val is not None:
            query = query.filter(Income.amount <= max_val)

    incomes = query.order_by(Income.date.desc()).all()
    deleted_incomes = (Income.query
        .filter_by(user_id=current_user.id, is_deleted=True)
        .order_by(Income.deleted_at.desc(), Income.date.desc())
        .all())
    filters  = dict(q=q, category=category, date_from=date_from,
                    date_to=date_to, amount_min=amount_min, amount_max=amount_max)

    category_rows = (db.session.query(Income.category)
        .filter(
            Income.user_id == current_user.id,
            Income.is_deleted.is_(False),
            Income.category.isnot(None),
            func.trim(Income.category) != "",
        )
        .distinct()
        .order_by(Income.category.asc())
        .all())
    all_categories = [row[0] for row in category_rows]
    if category and category not in all_categories:
        all_categories.append(category)

    return render_template("income/list.html",
        incomes=incomes, deleted_incomes=deleted_incomes, categories=all_categories, filters=filters)


@income_bp.route("/income/add", methods=["GET", "POST"])
@login_required
def add_income():
    if request.method == "POST":
        try:
            entry_mode = request.form.get("entry_mode", "manual")
            if entry_mode == "auto":
                date_str = request.form.get("date_auto")
            else:
                date_str = request.form.get("date")
            if not date_str:
                flash("Date is required.", "warning")
                return redirect(url_for("income.add_income"))
            try:
                date_val = datetime.strptime(date_str, "%Y-%m-%d").date()
            except Exception:
                flash("Invalid date. Please enter a valid date, month, and year.", "warning")
                return redirect(url_for("income.add_income"))
            if not (2000 <= date_val.year <= 2100):
                flash("Invalid date or year. Please enter a valid date.", "warning")
                return redirect(url_for("income.add_income"))
            today_val = date.today()
            if date_val > today_val:
                flash("Future dates are not allowed.", "warning")
                return redirect(url_for("income.add_income"))

            amount_raw = request.form.get("amount", "").strip()
            category = request.form.get("category", "").strip()
            note = request.form.get("note", "").strip()
            if not amount_raw:
                flash("Amount is required.", "warning")
                return redirect(url_for("income.add_income"))
            if not category:
                flash("Category is required.", "warning")
                return redirect(url_for("income.add_income"))

            inc = Income(
                user_id  = current_user.id,
                title    = f"{category} Transaction",
                amount   = float(amount_raw),
                category = category,
                date     = date_val,
                system_date = date.today(),
                note     = note,
            )
            db.session.add(inc)
            db.session.commit()
            flash("Income added!", "success")
            return redirect(url_for("income.list_income"))
        except Exception as e:
            flash(f"Error: {e}", "danger")
    all_categories = dropdown_categories(current_user.id, "income")

    return render_template("income/form.html",
        categories=all_categories, today=date.today().strftime("%Y-%m-%d"), income=None)


@income_bp.route("/income/edit/<int:iid>", methods=["GET", "POST"])
@login_required
def edit_income(iid):
    inc = Income.query.filter_by(id=iid, user_id=current_user.id, is_deleted=False).first_or_404()
    if request.method == "POST":
        try:
            entry_mode = request.form.get("entry_mode", "manual")
            if entry_mode == "auto":
                date_str = request.form.get("date_auto")
            else:
                date_str = request.form.get("date")
            if not date_str:
                flash("Date is required.", "warning")
                return redirect(url_for("income.edit_income", iid=iid))
            try:
                date_val = datetime.strptime(date_str, "%Y-%m-%d").date()
            except Exception:
                flash("Invalid date. Please enter a valid date, month, and year.", "warning")
                return redirect(url_for("income.edit_income", iid=iid))
            if not (2000 <= date_val.year <= 2100):
                flash("Invalid date or year. Please enter a valid date.", "warning")
                return redirect(url_for("income.edit_income", iid=iid))
            today_val = date.today()
            if date_val > today_val:
                flash("Future dates are not allowed.", "warning")
                return redirect(url_for("income.edit_income", iid=iid))

            amount_raw = request.form.get("amount", "").strip()
            category = request.form.get("category", "").strip()
            note = request.form.get("note", "").strip()
            if not amount_raw:
                flash("Amount is required.", "warning")
                return redirect(url_for("income.edit_income", iid=iid))
            if not category:
                flash("Category is required.", "warning")
                return redirect(url_for("income.edit_income", iid=iid))
            if not note:
                flash("Source / note is required.", "warning")
                return redirect(url_for("income.edit_income", iid=iid))

            inc.title    = f"{category} Transaction"
            inc.amount   = float(amount_raw)
            inc.category = category
            inc.date     = date_val
            inc.note     = note
            inc.updated_at = datetime.now(timezone.utc)
            db.session.commit()
            flash("Income updated!", "success")
            return redirect(url_for("income.list_income"))
        except Exception as e:
            flash(f"Error: {e}", "danger")
    all_categories = dropdown_categories(current_user.id, "income", extra_names=[inc.category])

    return render_template("income/form.html",
        categories=all_categories, income=inc, today=date.today().strftime("%Y-%m-%d"))


@income_bp.route("/income/delete/<int:iid>", methods=["POST"])
@login_required
def delete_income(iid):
    inc = Income.query.filter_by(id=iid, user_id=current_user.id, is_deleted=False).first_or_404()
    inc.is_deleted = True
    inc.deleted_at = datetime.now(timezone.utc)
    db.session.commit()
    flash("Income deleted.", "info")
    return redirect(url_for("income.list_income"))


@income_bp.route("/income/restore/<int:iid>", methods=["POST"])
@login_required
def restore_income(iid):
    inc = Income.query.filter_by(id=iid, user_id=current_user.id, is_deleted=True).first_or_404()
    inc.is_deleted = False
    inc.deleted_at = None
    db.session.commit()
    flash("Income restored.", "success")
    return redirect(url_for("income.list_income"))


@income_bp.route("/income/delete-permanent/<int:iid>", methods=["POST"])
@login_required
def delete_income_permanent(iid):
    inc = Income.query.filter_by(id=iid, user_id=current_user.id, is_deleted=True).first_or_404()
    db.session.delete(inc)
    db.session.commit()
    flash("Income permanently deleted.", "info")
    return redirect(url_for("income.list_income"))
