"""routes/api.py — JSON API for AJAX calls"""

from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from extensions import db
from models import Notification

api_bp = Blueprint("api", __name__)


@api_bp.route("/notifications")
@login_required
def get_notifications():
    n = (Notification.query
         .filter_by(user_id=current_user.id, is_read=False)
         .order_by(Notification.created_at.desc()).limit(10).all())
    return jsonify([x.to_dict() for x in n])


@api_bp.route("/notifications/read/<int:nid>", methods=["POST"])
@login_required
def mark_read(nid):
    n = Notification.query.filter_by(id=nid, user_id=current_user.id).first_or_404()
    n.is_read = True
    db.session.commit()
    return jsonify({"ok": True})


@api_bp.route("/notifications/read-all", methods=["POST"])
@login_required
def mark_all_read():
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    return jsonify({"ok": True})
