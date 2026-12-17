from datetime import datetime, timedelta
from flask import Blueprint, flash, redirect, render_template, request, url_for

from config import Config
from services.auth import get_current_user, role_required
from services.db import db
from services.notifications import notifier

customer_bp = Blueprint("customer", __name__, url_prefix="/customer")


@customer_bp.route("/dashboard")
@role_required("customer")
def dashboard():
    """Customer Portal: appointments, measurements, order tracking, delivery, feedback."""
    user = get_current_user()
    cid = user["user_id"]

    appointments = db.list_appointments(customer_id=cid)
    measurements = db.list_measurements(customer_id=cid)
    orders = db.list_orders(customer_id=cid)
    feedbacks = db.list_feedback(customer_id=cid)
    notifications = db.list_notifications(user_id=cid)[:8]

    active_orders = [o for o in orders if o.get("status") != "Delivered"]
    delivered_orders = [o for o in orders if o.get("status") == "Delivered"]

    return render_template(
        "customer_dashboard.html",
        appointments=appointments,
        measurements=measurements,
        orders=orders,
        feedbacks=feedbacks,
        notifications=notifications,
        active_order_count=len(active_orders),
        delivered_order_count=len(delivered_orders),
        garment_types=Config.GARMENT_TYPES,
        time_slots=Config.TIME_SLOTS,
        today_date=datetime.now().strftime("%Y-%m-%d"),
    )


@customer_bp.route("/appointments/book", methods=["POST"])
@role_required("customer")
def book_appointment():
    """Book a tailoring appointment and create/link a tailoring order with SNS confirmation."""
    user = get_current_user()
    garment_type = request.form.get("garment_type", "").strip()
    service_type = request.form.get("service_type", "New Custom Stitch").strip()
    appointment_date = request.form.get("appointment_date", "").strip()
    time_slot = request.form.get("time_slot", "").strip()
    measurement_id = request.form.get("measurement_id", "").strip()
    fabric_details = request.form.get("fabric_details", "").strip()
    delivery_method = request.form.get("delivery_method", "Home Delivery").strip()
    delivery_address = request.form.get("delivery_address", "").strip() or user.get("address", "")
    notes = request.form.get("notes", "").strip()

    if not garment_type or not appointment_date or not time_slot:
        flash("Please select garment type, appointment date, and time slot.", "danger")
        return redirect(url_for("customer.dashboard"))

    # Create the appointment first
    appointment = db.create_appointment(
        {
            "customer_id": user["user_id"],
            "customer_name": user["name"],
            "customer_email": user["email"],
            "customer_phone": user.get("phone", ""),
            "garment_type": garment_type,
            "service_type": service_type,
            "appointment_date": appointment_date,
            "time_slot": time_slot,
            "status": "Confirmed",
            "notes": notes,
        }
    )

    # Calculate default expected delivery date (7 days after appointment)
    try:
        appt_dt = datetime.strptime(appointment_date, "%Y-%m-%d")
        expected_delivery = (appt_dt + timedelta(days=7)).strftime("%Y-%m-%d")
    except ValueError:
        expected_delivery = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d")

    # Automatically create a linked order so customer can track it end-to-end
    order = db.create_order(
        {
            "appointment_id": appointment["appointment_id"],
            "customer_id": user["user_id"],
            "customer_name": user["name"],
            "measurement_id": measurement_id,
            "garment_type": garment_type,
            "fabric_details": fabric_details or "To be finalized at appointment",
            "style_notes": notes,
            "price": 0,
            "status": "Pending",
            "progress_notes": f"Appointment booked for {appointment_date} ({time_slot}). Awaiting tailor assignment.",
            "delivery_status": "Scheduled",
            "expected_delivery_date": expected_delivery,
            "delivery_method": delivery_method,
            "delivery_address": delivery_address,
            "created_by": user["name"],
        }
    )

    db.update_appointment(
        appointment["appointment_id"],
        {"linked_order_id": order["order_id"]},
    )

    # Trigger automatic booking confirmation notification via Amazon SNS / local log
    notifier.send_notification(
        user_id=user["user_id"],
        recipient_email=user["email"],
        recipient_phone=user.get("phone", ""),
        subject=f"Booking Confirmed: {appointment['appointment_id']}",
        message=(
            f"Dear {user['name']}, your tailoring appointment ({appointment['appointment_id']}) "
            f"for {garment_type} ({service_type}) is CONFIRMED for {appointment_date} at {time_slot}. "
            f"Order ID: {order['order_id']}. Expected delivery: {expected_delivery}."
        ),
    )

    flash(
        f"Appointment {appointment['appointment_id']} & Order {order['order_id']} confirmed! Notification sent.",
        "success",
    )
    return redirect(url_for("customer.dashboard"))


@customer_bp.route("/appointments/<appointment_id>/cancel", methods=["POST"])
@role_required("customer")
def cancel_appointment(appointment_id):
    """Allow customer to cancel their own appointment."""
    user = get_current_user()
    appt = db.get_appointment(appointment_id)
    if not appt or appt.get("customer_id") != user["user_id"]:
        flash("Appointment not found.", "danger")
        return redirect(url_for("customer.dashboard"))

    db.update_appointment(appointment_id, {"status": "Cancelled"})
    notifier.send_notification(
        user_id=user["user_id"],
        recipient_email=user["email"],
        subject=f"Appointment Cancelled: {appointment_id}",
        message=f"Your appointment {appointment_id} for {appt['garment_type']} has been cancelled.",
    )
    flash(f"Appointment {appointment_id} cancelled.", "info")
    return redirect(url_for("customer.dashboard"))


@customer_bp.route("/measurements/save", methods=["POST"])
@role_required("customer")
def save_measurement():
    """Save a new customer clothing & measurement profile."""
    user = get_current_user()
    profile_name = request.form.get("profile_name", "").strip() or "My Standard Fit"
    garment_type = request.form.get("garment_type", "").strip()
    if not garment_type:
        flash("Please select a garment type for your measurement profile.", "danger")
        return redirect(url_for("customer.dashboard"))

    meas = db.create_measurement(
        {
            "customer_id": user["user_id"],
            "customer_name": user["name"],
            "profile_name": profile_name,
            "garment_type": garment_type,
            "unit": request.form.get("unit", "inches"),
            "chest": request.form.get("chest", "").strip(),
            "waist": request.form.get("waist", "").strip(),
            "hip": request.form.get("hip", "").strip(),
            "shoulder": request.form.get("shoulder", "").strip(),
            "sleeve_length": request.form.get("sleeve_length", "").strip(),
            "garment_length": request.form.get("garment_length", "").strip(),
            "neck": request.form.get("neck", "").strip(),
            "inseam": request.form.get("inseam", "").strip(),
            "custom_notes": request.form.get("custom_notes", "").strip(),
            "updated_by": user["name"],
        }
    )

    flash(f"Measurement profile '{meas['profile_name']}' saved ({meas['measurement_id']}).", "success")
    return redirect(url_for("customer.dashboard"))


@customer_bp.route("/orders/<order_id>/attach-measurement", methods=["POST"])
@role_required("customer")
def attach_measurement(order_id):
    """Attach or update measurement profile on an existing customer order."""
    user = get_current_user()
    order = db.get_order(order_id)
    if not order or order.get("customer_id") != user["user_id"]:
        flash("Order not found.", "danger")
        return redirect(url_for("customer.dashboard"))

    measurement_id = request.form.get("measurement_id", "").strip()
    db.update_order(
        order_id,
        {"measurement_id": measurement_id},
        actor_name=user["name"],
        note=f"Customer linked measurement profile {measurement_id}",
    )
    flash(f"Measurement linked to order {order_id}.", "success")
    return redirect(url_for("customer.dashboard"))


@customer_bp.route("/feedback/submit", methods=["POST"])
@role_required("customer")
def submit_feedback():
    """Submit rating (1-5) and feedback comment."""
    user = get_current_user()
    order_id = request.form.get("order_id", "").strip()
    comment = request.form.get("comment", "").strip()

    try:
        rating = int(request.form.get("rating", "5"))
    except ValueError:
        rating = 5
    rating = max(1, min(5, rating))

    if not comment:
        flash("Please write a short feedback comment.", "danger")
        return redirect(url_for("customer.dashboard"))

    tailor_name = ""
    if order_id:
        order = db.get_order(order_id)
        if order and order.get("customer_id") == user["user_id"]:
            tailor_name = order.get("tailor_name", "")

    db.create_feedback(
        {
            "customer_id": user["user_id"],
            "customer_name": user["name"],
            "order_id": order_id,
            "tailor_name": tailor_name,
            "rating": rating,
            "comment": comment,
        }
    )

    flash("Thank you! Your feedback and rating have been submitted.", "success")
    return redirect(url_for("customer.dashboard"))
