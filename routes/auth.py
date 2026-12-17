from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from services.auth import get_current_user, hash_password, verify_password
from services.db import db
from services.notifications import notifier

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Customer self-registration."""
    if get_current_user():
        return redirect(url_for("main.dashboard_redirect"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not email or not password:
            flash("Name, email, and password are required.", "danger")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return render_template("register.html")

        if db.get_user_by_email(email):
            flash("An account with this email already exists. Please log in.", "warning")
            return redirect(url_for("auth.login"))

        user = db.create_user(
            {
                "name": name,
                "email": email,
                "phone": phone,
                "address": address,
                "password_hash": hash_password(password),
                "role": "customer",
            }
        )

        notifier.send_notification(
            user_id=user["user_id"],
            recipient_email=user["email"],
            recipient_phone=user.get("phone", ""),
            subject="Welcome to TailorBooking!",
            message=(
                f"Hello {user['name']}, your TailorBooking customer account has been created. "
                "You can now book appointments and manage your tailoring orders online."
            ),
        )

        session["user_id"] = user["user_id"]
        session["role"] = user["role"]
        flash("Registration successful! Welcome to TailorBooking.", "success")
        return redirect(url_for("customer.dashboard"))

    return render_template("register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Unified login page for Customers, Tailors, and Admins."""
    if get_current_user():
        return redirect(url_for("main.dashboard_redirect"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = db.get_user_by_email(email)
        if not user or not verify_password(user["password_hash"], password):
            flash("Invalid email or password.", "danger")
            return render_template("login.html")

        if not user.get("is_active", True):
            flash("Your account is currently deactivated. Please contact the Admin.", "danger")
            return render_template("login.html")

        session["user_id"] = user["user_id"]
        session["role"] = user["role"]
        flash(f"Welcome back, {user['name']}!", "success")
        return redirect(url_for("main.dashboard_redirect"))

    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    """Clear session and redirect to homepage."""
    session.clear()
    flash("You have been logged out safely.", "info")
    return redirect(url_for("main.index"))
