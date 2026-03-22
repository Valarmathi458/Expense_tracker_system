"""utils/categories.py — Category utilities (defaults + per-user overrides)."""

from models import Category, EXPENSE_CATEGORIES, INCOME_CATEGORIES

EXPENSE_DROPDOWN_CATEGORIES = [
    "Food",
    "Travel",
    "Rent",
    "Utilities",
    "Salary",
    "Office Supplies",
    "Maintenance",
    "Marketing",
    "Transport",
    "Miscellaneous",
]

INCOME_DROPDOWN_CATEGORIES = [
    "Sales",
    "Service Revenue",
    "Interest",
    "Investment",
    "Commission",
    "Rent Received",
    "Consulting",
    "Bonus",
    "Refund",
    "Other Income",
]


def _hidden_default_type(cat_type: str) -> str:
    # Stored as rows in `categories` table without changing schema.
    # These rows are only used to hide built-in defaults per-user.
    # NOTE: Category.type is String(20), so keep this short.
    return f"{cat_type}_def_hide"


def hidden_default_names(user_id: int, cat_type: str) -> set[str]:
    rows = Category.query.filter_by(user_id=user_id, type=_hidden_default_type(cat_type)).all()
    return {r.name for r in rows}


def filtered_default_categories(user_id: int, cat_type: str) -> list[str]:
    base = EXPENSE_CATEGORIES if cat_type == "expense" else INCOME_CATEGORIES
    hidden = hidden_default_names(user_id, cat_type)
    return [c for c in base if c not in hidden]


def user_custom_category_names(user_id: int, cat_type: str) -> list[str]:
    rows = Category.query.filter_by(user_id=user_id, type=cat_type).all()
    return [r.name for r in rows]


def effective_categories(user_id: int, cat_type: str) -> list[str]:
    """Defaults (minus hidden) + custom categories, de-duplicated."""
    defaults = filtered_default_categories(user_id, cat_type)
    custom = user_custom_category_names(user_id, cat_type)
    seen = set()
    out: list[str] = []
    for name in defaults + custom:
        if name in seen:
            continue
        seen.add(name)
        out.append(name)
    return out


def dropdown_categories(user_id: int, cat_type: str, extra_names: list[str] | None = None) -> list[str]:
    """UI-only category options for page dropdowns."""
    base = EXPENSE_DROPDOWN_CATEGORIES if cat_type == "expense" else INCOME_DROPDOWN_CATEGORIES
    custom = user_custom_category_names(user_id, cat_type)
    seen = set()
    out: list[str] = []
    for name in base + custom + (extra_names or []):
        if not name or name in seen:
            continue
        seen.add(name)
        out.append(name)
    return out


def budget_dropdown_categories(user_id: int, extra_names: list[str] | None = None) -> list[str]:
    """UI-only budget dropdown options: expense + income categories together."""
    seen = set()
    out: list[str] = []
    names = (
        dropdown_categories(user_id, "expense")
        + dropdown_categories(user_id, "income")
        + (extra_names or [])
    )
    for name in names:
        if not name or name in seen:
            continue
        seen.add(name)
        out.append(name)
    return out
