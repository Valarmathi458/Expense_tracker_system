"""
routes/expenses.py — Expense CRUD + CSV Export
"""

from flask import Blueprint, render_template, redirect, url_for, flash, request, send_file, current_app
from flask_login import login_required, current_user
import os
from werkzeug.utils import secure_filename
from extensions import db
from models import Expense
from utils.categories import dropdown_categories
from utils.notifications import fire_budget_alerts
from datetime import datetime, date, timezone
from sqlalchemy import func
import csv, io
import re

expenses_bp = Blueprint("expenses", __name__)
TITLE_RE = re.compile(r"[A-Za-z]")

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


def _is_valid_expense_title(value):
    text = (value or "").strip()
    return bool(text) and bool(TITLE_RE.search(text))


@expenses_bp.route("/expenses")
@login_required
def list_expenses():
    q          = request.args.get("q", "")
    category   = request.args.get("category", "")
    date_from  = request.args.get("date_from", "")
    date_to    = request.args.get("date_to", "")
    amount_min = request.args.get("amount_min", "")
    amount_max = request.args.get("amount_max", "")

    query = Expense.query.filter_by(user_id=current_user.id, is_deleted=False)
    if q:          query = query.filter(Expense.title.ilike(f"%{q}%"))
    if category:   query = query.filter_by(category=category)
    if date_from:
        df = _parse_date(date_from)
        if df:
            query = query.filter(Expense.date >= df)
    if date_to:
        dt = _parse_date(date_to)
        if dt:
            query = query.filter(Expense.date <= dt)
    if amount_min is not None and amount_min != "":
        min_val = _parse_float(amount_min)
        if min_val is not None:
            query = query.filter(Expense.amount >= min_val)
    if amount_max is not None and amount_max != "":
        max_val = _parse_float(amount_max)
        if max_val is not None:
            query = query.filter(Expense.amount <= max_val)

    expenses = query.order_by(Expense.date.desc()).all()
    deleted_expenses = (Expense.query
        .filter_by(user_id=current_user.id, is_deleted=True)
        .order_by(Expense.deleted_at.desc(), Expense.date.desc())
        .all())
    filters  = dict(q=q, category=category, date_from=date_from,
                    date_to=date_to, amount_min=amount_min, amount_max=amount_max)

    category_rows = (db.session.query(Expense.category)
        .filter(
            Expense.user_id == current_user.id,
            Expense.is_deleted.is_(False),
            Expense.category.isnot(None),
            func.trim(Expense.category) != "",
        )
        .distinct()
        .order_by(Expense.category.asc())
        .all())
    all_categories = [row[0] for row in category_rows]
    if category and category not in all_categories:
        all_categories.append(category)

    return render_template("expenses/list.html",
        expenses=expenses, deleted_expenses=deleted_expenses, categories=all_categories, filters=filters)


@expenses_bp.route("/expenses/add", methods=["GET", "POST"])
@login_required
def add_expense():
    if request.method == "POST":
        try:
            # Determine which date field to use based on entry mode
            entry_mode = request.form.get("entry_mode", "manual")
            if entry_mode == "auto":
                date_str = request.form.get("date_auto")
            else:
                date_str = request.form.get("date")
            if not date_str:
                flash("Date is required.", "warning")
                return redirect(url_for("expenses.add_expense"))
            try:
                date_val = datetime.strptime(date_str, "%Y-%m-%d").date()
            except Exception:
                flash("Invalid date. Please enter a valid date, month, and year.", "warning")
                return redirect(url_for("expenses.add_expense"))
            today_val = date.today()
            if not (2000 <= date_val.year <= 2100):
                flash("Invalid year. Please enter a valid year.", "warning")
                return redirect(url_for("expenses.add_expense"))
            if date_val > today_val:
                print(f"DEBUG: Future date blocked: {date_val} > {today_val}")
                flash("Future dates are not allowed.", "warning")
                return redirect(url_for("expenses.add_expense"))

            title = request.form.get("title", "").strip()
            if not _is_valid_expense_title(title):
                flash("Title must contain words. Numbers-only titles are not allowed.", "warning")
                return redirect(url_for("expenses.add_expense"))

            bill_image_path = None
            if "bill_image" in request.files:
                file = request.files["bill_image"]
                if file and file.filename != "":
                    filename = secure_filename(file.filename)
                    filename = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{filename}"
                    upload_folder = os.path.join(current_app.root_path, 'static', 'uploads', 'bills')
                    os.makedirs(upload_folder, exist_ok=True)
                    file.save(os.path.join(upload_folder, filename))
                    bill_image_path = f"uploads/bills/{filename}"

            exp = Expense(
                user_id      = current_user.id,
                title        = title,
                amount       = float(request.form["amount"]),
                category     = request.form["category"],
                date         = date_val,
                system_date  = date.today(),
                note         = request.form.get("note", "").strip(),
                is_recurring = request.form.get("is_recurring") == "on",
                bill_image   = bill_image_path,
                extracted_text = request.form.get("extracted_text", "")
            )
            db.session.add(exp)
            db.session.commit()
            fire_budget_alerts(current_user.id, date_val.year, date_val.month, request.form["category"], source="expense")
            flash("Expense added!", "success")
            return redirect(url_for("expenses.list_expenses"))
        except Exception as e:
            flash(f"Error: {e}", "danger")

    all_categories = dropdown_categories(current_user.id, "expense")

    return render_template("expenses/form.html",
        categories=all_categories, today=date.today().strftime("%Y-%m-%d"), expense=None)


@expenses_bp.route("/expenses/edit/<int:eid>", methods=["GET", "POST"])
@login_required
def edit_expense(eid):
    exp = Expense.query.filter_by(id=eid, user_id=current_user.id, is_deleted=False).first_or_404()
    original_category = exp.category
    original_date = exp.date

    if request.method == "POST":
        try:
            # Determine which date field to use based on entry mode
            entry_mode = request.form.get("entry_mode", "manual")
            if entry_mode == "auto":
                date_str = request.form.get("date_auto")
            else:
                date_str = request.form.get("date")
            if not date_str:
                flash("Date is required.", "warning")
                return redirect(url_for("expenses.edit_expense", eid=eid))
            try:
                date_val = datetime.strptime(date_str, "%Y-%m-%d").date()
            except Exception:
                flash("Invalid date. Please enter a valid date, month, and year.", "warning")
                return redirect(url_for("expenses.edit_expense", eid=eid))
            today_val = date.today()
            if not (2000 <= date_val.year <= 2100):
                flash("Invalid year. Please enter a valid year.", "warning")
                return redirect(url_for("expenses.edit_expense", eid=eid))
            if date_val > today_val:
                flash("Future dates are not allowed.", "warning")
                return redirect(url_for("expenses.edit_expense", eid=eid))

            title = request.form.get("title", "").strip()
            if not _is_valid_expense_title(title):
                flash("Title must contain words. Numbers-only titles are not allowed.", "warning")
                return redirect(url_for("expenses.edit_expense", eid=eid))

            if "bill_image" in request.files:
                file = request.files["bill_image"]
                if file and file.filename != "":
                    filename = secure_filename(file.filename)
                    filename = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{filename}"
                    upload_folder = os.path.join(current_app.root_path, 'static', 'uploads', 'bills')
                    os.makedirs(upload_folder, exist_ok=True)
                    file.save(os.path.join(upload_folder, filename))
                    exp.bill_image = f"uploads/bills/{filename}"
                    
            if "extracted_text" in request.form and request.form["extracted_text"]:
                exp.extracted_text = request.form["extracted_text"]

            exp.title        = title
            exp.amount       = float(request.form["amount"])
            exp.category     = request.form["category"]
            exp.date         = date_val
            exp.note         = request.form.get("note", "").strip()
            exp.is_recurring = request.form.get("is_recurring") == "on"
            exp.updated_at   = datetime.now(timezone.utc)
            db.session.commit()
            fire_budget_alerts(current_user.id, date_val.year, date_val.month, exp.category)
            if original_category != exp.category or original_date != exp.date:
                fire_budget_alerts(current_user.id, original_date.year, original_date.month, original_category)
            flash("Expense updated!", "success")
            return redirect(url_for("expenses.list_expenses"))
        except Exception as e:
            flash(f"Error: {e}", "danger")

    all_categories = dropdown_categories(current_user.id, "expense", extra_names=[exp.category])

    return render_template("expenses/form.html",
        categories=all_categories, expense=exp, today=date.today().strftime("%Y-%m-%d"))


@expenses_bp.route("/expenses/delete/<int:eid>", methods=["POST"])
@login_required
def delete_expense(eid):
    exp = Expense.query.filter_by(id=eid, user_id=current_user.id, is_deleted=False).first_or_404()
    exp.is_deleted = True
    exp.deleted_at = datetime.now(timezone.utc)
    db.session.commit()
    flash("Expense deleted.", "info")
    return redirect(url_for("expenses.list_expenses"))


@expenses_bp.route("/expenses/restore/<int:eid>", methods=["POST"])
@login_required
def restore_expense(eid):
    exp = Expense.query.filter_by(id=eid, user_id=current_user.id, is_deleted=True).first_or_404()
    exp.is_deleted = False
    exp.deleted_at = None
    db.session.commit()
    flash("Expense restored.", "success")
    return redirect(url_for("expenses.list_expenses"))


@expenses_bp.route("/expenses/delete-permanent/<int:eid>", methods=["POST"])
@login_required
def delete_expense_permanent(eid):
    exp = Expense.query.filter_by(id=eid, user_id=current_user.id, is_deleted=True).first_or_404()
    db.session.delete(exp)
    db.session.commit()
    flash("Expense permanently deleted.", "info")
    return redirect(url_for("expenses.list_expenses"))


@expenses_bp.route("/expenses/export")
@login_required
def export_csv():
    expenses = (Expense.query.filter_by(user_id=current_user.id, is_deleted=False)
                .order_by(Expense.date.desc()).all())
    out = io.StringIO()
    w   = csv.writer(out)
    w.writerow(["Date", "Title", "Category", "Amount", "Note", "Recurring"])
    for e in expenses:
        w.writerow([e.date, e.title, e.category, e.amount, e.note, e.is_recurring])
    out.seek(0)
    return send_file(
        io.BytesIO(out.getvalue().encode()),
        mimetype="text/csv",
        as_attachment=True,
        download_name="expenses_export.csv",
    )
