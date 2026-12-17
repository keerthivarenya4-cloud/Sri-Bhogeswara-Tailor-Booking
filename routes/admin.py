from flask import Blueprint, flash, redirect, render_template, request, url_for

from config import Config
from services.auth import get_current_user, hash_password, role_required
from services.db import db
from services.notifications import notifier

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    """Admin Control Center: manage customers, tailors, appointments, orders, feedback."""
    customers = db.list_users(role="customer")
    tailors = db.list_users(role="tailor")
    appointments = db.list_appointments()
    orders = db.list_orders()
    feedbacks = db.list_feedback()
    notifications = db.list_notifications()[:10]

    status_filter = request.args.get("status", "").strip()
    filtered_orders = (
        [o for o in orders if o.get("status") == status_filter]
        if status_filter
        else orders
    )

    pending_orders = [o for o in orders if o.get("status") == "Pending"]
    delivered_orders = [o for o in orders if o.get("status") == "Delivered"]
    avg_rating = (
        round(sum(f.get("rating", 0) for f in feedbacks) / len(feedbacks), 1)
        if feedbacks
        else 0.0
    )

    return render_template(
        "admin_dashboard.html",
        customers=customers,
        tailors=tailors,
        appointments=appointments,
        orders=filtered_orders,
        all_orders_count=len(orders),
        pending_orders_count=len(pending_orders),
        delivered_orders_count=len(delivered_orders),
        avg_rating=avg_rating,
        feedbacks=feedbacks,
        notifications=notifications,
        status_filter=status_filter,
        order_statuses=Config.ORDER_STATUSES,
        appointment_statuses=Config.APPOINTMENT_STATUSES,
    )


@admin_bp.route("/tailors/add", methods=["POST"])
@role_required("admin")
def add_tailor():
    """Create a new Tailor account."""
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    phone = request.form.get("phone", "").strip()
    specialty = request.form.get("specialty", "General Custom Tailoring").strip()
    password = request.form.get("password", "").strip() or "tailor123"

    try:
        experience = int(request.form.get("experience_years", "3"))
    except ValueError:
        experience = 3

    if not name or not email:
        flash("Tailor name and email are required.", "danger")
        return redirect(url_for("admin.dashboard"))

    if db.get_user_by_email(email):
        flash(f"A user with email {email} already exists.", "warning")
        return redirect(url_for("admin.dashboard"))

    db.create_user(
        {
            "name": name,
            "email": email,
            "phone": phone,
            "specialty": specialty,
            "experience_years": experience,
            "password_hash": hash_password(password),
            "role": "tailor",
        }
    )
    flash(f"Tailor '{name}' added successfully.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/users/<user_id>/toggle", methods=["POST"])
@role_required("admin")
def toggle_user(user_id):
    """Activate or deactivate a customer or tailor account."""
    current = get_current_user()
    if user_id == current["user_id"]:
        flash("You cannot deactivate your own admin account.", "warning")
        return redirect(url_for("admin.dashboard"))

    target = db.get_user_by_id(user_id)
    if not target:
        flash("User not found.", "danger")
        return redirect(url_for("admin.dashboard"))

    new_state = not target.get("is_active", True)
    db.update_user(user_id, {"is_active": new_state})
    state_label = "activated" if new_state else "deactivated"
    flash(f"Account for {target['name']} ({target['role']}) {state_label}.", "info")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/orders/<order_id>/assign", methods=["POST"])
@role_required("admin")
def assign_order(order_id):
    """Assign an order to a tailor and optionally update price / delivery date."""
    admin = get_current_user()
    order = db.get_order(order_id)
    if not order:
        flash("Order not found.", "danger")
        return redirect(url_for("admin.dashboard"))

    tailor_id = request.form.get("tailor_id", "").strip()
    tailor = db.get_user_by_id(tailor_id) if tailor_id else None
    if not tailor or tailor.get("role") != "tailor":
        flash("Please select a valid tailor.", "danger")
        return redirect(url_for("admin.dashboard"))

    price_str = request.form.get("price", "").strip()
    expected_date = request.form.get("expected_delivery_date", "").strip()

    updates = {
        "tailor_id": tailor["user_id"],
        "tailor_name": tailor["name"],
    }
    if order.get("status") == "Pending":
        updates["status"] = "Assigned"
    if price_str:
        try:
            updates["price"] = float(price_str)
        except ValueError:
            pass
    if expected_date:
        updates["expected_delivery_date"] = expected_date

    db.update_order(
        order_id,
        updates,
        actor_name=f"Admin {admin['name']}",
        note=f"Assigned to Tailor {tailor['name']}",
    )

    customer = db.get_user_by_id(order["customer_id"])
    if customer:
        notifier.send_notification(
            user_id=customer["user_id"],
            recipient_email=customer.get("email", ""),
            subject=f"Tailor Assigned for Order {order_id}",
            message=(
                f"Dear {customer['name']}, Master Tailor {tailor['name']} has been assigned "
                f"to your order {order_id} ({order['garment_type']})."
            ),
        )

    notifier.send_notification(
        user_id=tailor["user_id"],
        recipient_email=tailor.get("email", ""),
        subject=f"New Order Assigned: {order_id}",
        message=(
            f"Hi {tailor['name']}, you have been assigned Order {order_id} "
            f"({order['garment_type']}) for customer {order['customer_name']}."
        ),
    )

    flash(f"Order {order_id} assigned to Tailor {tailor['name']}.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/appointments/<appointment_id>/update", methods=["POST"])
@role_required("admin")
def update_appointment(appointment_id):
    """Confirm, reschedule, complete, or cancel a customer appointment."""
    appt = db.get_appointment(appointment_id)
    if not appt:
        flash("Appointment not found.", "danger")
        return redirect(url_for("admin.dashboard"))

    new_status = request.form.get("status", appt["status"])
    new_date = request.form.get("appointment_date", appt["appointment_date"]).strip()
    new_slot = request.form.get("time_slot", appt["time_slot"]).strip()

    db.update_appointment(
        appointment_id,
        {
            "status": new_status,
            "appointment_date": new_date,
            "time_slot": new_slot,
        },
    )

    notifier.send_notification(
        user_id=appt["customer_id"],
        recipient_email=appt.get("customer_email", ""),
        subject=f"Appointment {new_status}: {appointment_id}",
        message=(
            f"Hello {appt['customer_name']}, your appointment {appointment_id} "
            f"is now '{new_status}' for {new_date} ({new_slot})."
        ),
    )

    flash(f"Appointment {appointment_id} updated to '{new_status}'.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/feedback/<feedback_id>/update", methods=["POST"])
@role_required("admin")
def update_feedback(feedback_id):
    """Reply to customer feedback and control visibility status."""
    admin_reply = request.form.get("admin_reply", "").strip()
    status = request.form.get("status", "Published")

    updated = db.update_feedback(
        feedback_id,
        {
            "admin_reply": admin_reply,
            "status": status,
        },
    )
    if not updated:
        flash("Feedback entry not found.", "danger")
    else:
        flash(f"Feedback {feedback_id} updated ({status}).", "success")
    return redirect(url_for("admin.dashboard"))
