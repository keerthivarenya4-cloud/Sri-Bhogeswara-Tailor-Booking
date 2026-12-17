from functools import wraps
from flask import flash, redirect, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from services.db import db


def hash_password(plain_password: str) -> str:
    """Hash a password using Werkzeug PBKDF2-SHA256."""
    return generate_password_hash(plain_password)


def verify_password(password_hash: str, plain_password: str) -> bool:
    """Verify a password against its stored hash."""
    return check_password_hash(password_hash, plain_password)


def get_current_user():
    """Return the logged-in user record from DB, or None."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    user = db.get_user_by_id(user_id)
    if not user or not user.get("is_active", True):
        session.clear()
        return None
    return user


def login_required(view_func):
    """Redirect unauthenticated visitors to the login page."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not get_current_user():
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("auth.login"))
        return view_func(*args, **kwargs)

    return wrapped


def role_required(*allowed_roles):
    """Restrict access to users whose role matches allowed_roles."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            user = get_current_user()
            if not user:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("auth.login"))
            if user.get("role") not in allowed_roles:
                flash("You do not have permission to view that page.", "danger")
                return redirect(url_for("main.dashboard_redirect"))
            return view_func(*args, **kwargs)

        return wrapped

    return decorator
