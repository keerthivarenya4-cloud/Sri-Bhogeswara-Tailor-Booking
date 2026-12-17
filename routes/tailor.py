from flask import Blueprint, flash, redirect, render_template, request, url_for

from config import Config
from services.auth import get_current_user, role_required
from services.db import db
from services.notifications import notifier

tailor_bp = Blueprint("tailor", __name__, url_prefix="/tailor")


@tailor_bp.route("/dashboard")
@role_required("tailor")
def dashboard():
    """Tailor Portal: assigned orders, order progress, customer measurements, delivery updates."""
    user = get_current_user()
    orders = db.list_orders(tailor_id=user["user_id"])

    # Gather measurement details for customers of assigned orders
    measurements_by_id = {}
    customer_ids = set()
    for order in orders:
        customer_ids.add(order["customer_id"])
        mid = order.get("measurement_id")
        if mid and mid not in measurements_by_id:
            meas = db.get_measurement(mid)
            if meas:
                measurements_by_id[mid] = meas

    customer_measurements = [
        m for m in db.list_measurements() if m.get("customer_id") in customer_ids
    ]

    in_progress = [o for o in orders if o.get("status") not in ("Delivered",)]
    completed = [o for o in orders if o.get("status") == "Delivered"]

    return render_template(
        "tailor_dashboard.html",
        orders=orders,
        measurements_by_id=measurements_by_id,
        customer_measurements=customer_measurements,
        in_progress_count=len(in_progress),
        completed_count=len(completed),
        order_statuses=Config.ORDER_STATUSES,
        delivery_statuses=Config.DELIVERY_STATUSES,
    )


@tailor_bp.route("/orders/<order_id>/update", methods=["POST"])
@role_required("tailor")
def update_order(order_id):
    """Update order progress status, progress notes, and delivery schedule/status."""
    user = get_current_user()
    order = db.get_order(order_id)
    if not order or order.get("tailor_id") != user["user_id"]:
        flash("Order not found or not assigned to you.", "danger")
        return redirect(url_for("tailor.dashboard"))

    new_status = request.form.get("status", order["status"])
    delivery_status = request.form.get("delivery_status", order.get("delivery_status", "Scheduled"))
    expected_delivery_date = request.form.get(
        "expected_delivery_date", order.get("expected_delivery_date", "")
    ).strip()
    progress_notes = request.form.get("progress_notes", "").strip()

    updates = {
        "status": new_status,
        "delivery_status": delivery_status,
        "expected_delivery_date": expected_delivery_date,
    }
    if progress_notes:
        updates["progress_notes"] = progress_notes

    if new_status == "Delivered":
        updates["delivery_status"] = "Delivered"

    updated_order = db.update_order(
        order_id,
        updates,
        actor_name=f"Tailor {user['name']}",
        note=progress_notes or f"Status: {new_status} | Delivery: {delivery_status}",
    )

    customer = db.get_user_by_id(order["customer_id"])
    if customer:
        notifier.send_notification(
            user_id=customer["user_id"],
            recipient_email=customer.get("email", ""),
            subject=f"Order Update ({order_id}): {new_status}",
            message=(
                f"Hi {customer['name']}, your order {order_id} ({order['garment_type']}) "
                f"is now '{new_status}'. Delivery status: '{updated_order['delivery_status']}'. "
                f"Expected delivery: {expected_delivery_date or 'TBD'}."
            ),
        )

    flash(f"Order {order_id} updated to '{new_status}'. Customer notified.", "success")
    return redirect(url_for("tailor.dashboard"))


@tailor_bp.route("/measurements/<measurement_id>/update", methods=["POST"])
@role_required("tailor")
def update_measurement(measurement_id):
    """Allow assigned tailor to refine or update customer body measurements."""
    user = get_current_user()
    meas = db.get_measurement(measurement_id)
    if not meas:
        flash("Measurement profile not found.", "danger")
        return redirect(url_for("tailor.dashboard"))

    # Verify tailor has an order for this customer
    tailor_orders = db.list_orders(tailor_id=user["user_id"])
    if not any(o.get("customer_id") == meas.get("customer_id") for o in tailor_orders):
        flash("You can only edit measurements for your assigned customers.", "danger")
        return redirect(url_for("tailor.dashboard"))

    updates = {
        "chest": request.form.get("chest", meas.get("chest", "")).strip(),
        "waist": request.form.get("waist", meas.get("waist", "")).strip(),
        "hip": request.form.get("hip", meas.get("hip", "")).strip(),
        "shoulder": request.form.get("shoulder", meas.get("shoulder", "")).strip(),
        "sleeve_length": request.form.get("sleeve_length", meas.get("sleeve_length", "")).strip(),
        "garment_length": request.form.get("garment_length", meas.get("garment_length", "")).strip(),
        "neck": request.form.get("neck", meas.get("neck", "")).strip(),
        "inseam": request.form.get("inseam", meas.get("inseam", "")).strip(),
        "custom_notes": request.form.get("custom_notes", meas.get("custom_notes", "")).strip(),
        "updated_by": f"Tailor {user['name']}",
    }

    db.update_measurement(measurement_id, updates)
    flash(f"Measurements {measurement_id} updated by Tailor {user['name']}.", "success")
    return redirect(url_for("tailor.dashboard"))
