from flask import Blueprint, flash, jsonify, redirect, render_template, url_for

from config import Config
from services.auth import get_current_user, login_required
from services.db import db

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    """Public landing page showcasing services, process, and verified customer reviews."""
    reviews = db.list_feedback(only_published=True)[:4]
    tailors = [t for t in db.list_users(role="tailor") if t.get("is_active", True)]
    return render_template(
        "index.html",
        reviews=reviews,
        tailor_count=len(tailors),
        garment_types=Config.GARMENT_TYPES,
    )


@main_bp.route("/dashboard")
@login_required
def dashboard_redirect():
    """Send each authenticated user to their role-specific dashboard."""
    user = get_current_user()
    role = user.get("role")
    if role == "admin":
        return redirect(url_for("admin.dashboard"))
    if role == "tailor":
        return redirect(url_for("tailor.dashboard"))
    return redirect(url_for("customer.dashboard"))


@main_bp.route("/orders/<order_id>")
@login_required
def order_detail(order_id):
    """Detailed order tracking, measurement snapshot, and delivery timeline view."""
    user = get_current_user()
    order = db.get_order(order_id)
    if not order:
        flash("Order not found.", "danger")
        return redirect(url_for("main.dashboard_redirect"))

    # Enforce access control: customer sees own orders, tailor sees assigned, admin sees all
    role = user.get("role")
    if role == "customer" and order.get("customer_id") != user["user_id"]:
        flash("Access denied to this order.", "danger")
        return redirect(url_for("customer.dashboard"))
    if role == "tailor" and order.get("tailor_id") != user["user_id"]:
        flash("This order is not assigned to you.", "danger")
        return redirect(url_for("tailor.dashboard"))

    measurement = None
    if order.get("measurement_id"):
        measurement = db.get_measurement(order["measurement_id"])

    return render_template(
        "order_detail.html",
        order=order,
        measurement=measurement,
        order_statuses=Config.ORDER_STATUSES,
    )


@main_bp.route("/health")
def health():
    """Health check endpoint for EC2 / load balancer monitoring."""
    return jsonify(
        {
            "status": "healthy",
            "service": "TailorBooking",
            "storage_mode": Config.STORAGE_MODE,
        }
    )
