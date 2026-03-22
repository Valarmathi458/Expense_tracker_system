"""utils/helpers.py - Jinja2 template globals."""

from decimal import Decimal, InvalidOperation
from datetime import timezone

CATEGORY_ICONS = {
    "Food": "🍔",
    "Travel": "✈️",
    "Bills": "🧾",
    "Shopping": "🛍️",
    "Entertainment": "🎬",
    "Health": "❤️",
    "Education": "📚",
    "Other": "💡",
    "Salary": "💼",
    "Freelance": "💻",
    "Investment": "📈",
    "Gift": "🎁",
}

CAT_COLORS = {
    "Food": "#f59e0b",
    "Travel": "#3b82f6",
    "Bills": "#ef4444",
    "Shopping": "#ec4899",
    "Entertainment": "#8b5cf6",
    "Health": "#22c55e",
    "Education": "#14b8a6",
    "Other": "#6b7280",
}


def _to_decimal(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal("0")


def _money_sign(value):
    amount = _to_decimal(value)
    if amount > 0:
        return "+"
    if amount < 0:
        return "-"
    return ""


def _money_abs(value):
    return abs(_to_decimal(value))


def register_helpers(app):
    @app.template_global()
    def cat_icon(cat):
        return CATEGORY_ICONS.get(cat, "💡")

    @app.template_global()
    def cat_color(cat):
        return CAT_COLORS.get(cat, "#6b7280")

    @app.template_global()
    def cat_slug(cat):
        return cat.lower().replace(" ", "-")

    @app.template_global()
    def format_user_id(user_id):
        try:
            numeric_id = int(user_id)
        except (TypeError, ValueError):
            return "AES000"
        return f"AES{numeric_id:03d}"

    @app.template_global()
    def full_money(value):
        return f"{_money_sign(value)}₹{_money_abs(value):,.2f}"

    @app.template_global()
    def compact_money(value):
        amount = _money_abs(value)
        sign = _money_sign(value)

        if amount >= Decimal("10000000"):
            compact = amount / Decimal("10000000")
            suffix = "Cr"
        elif amount >= Decimal("100000"):
            compact = amount / Decimal("100000")
            suffix = "L"
        elif amount >= Decimal("1000000"):
            compact = amount / Decimal("1000000")
            suffix = "M"
        elif amount >= Decimal("1000"):
            compact = amount / Decimal("1000")
            suffix = "K"
        else:
            return f"{sign}₹{amount:,.2f}"

        compact = compact.quantize(Decimal("0.1"))
        compact_str = f"{compact:f}".rstrip("0").rstrip(".")
        return f"{sign}₹{compact_str}{suffix}"

    @app.template_global()
    def format_last_updated(value):
        if not value:
            return "-"

        dt = value
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc).astimezone()

        return dt.strftime("%d/%m/%Y %I:%M %p")
