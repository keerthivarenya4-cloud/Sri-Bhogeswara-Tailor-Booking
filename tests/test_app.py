import os
import sys
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from config import Config
from scripts.seed_data import seed_if_empty
from services.db import DatabaseService, LocalJsonBackend, _from_dynamodb_safe, _to_dynamodb_safe, db
from services.notifications import NotificationService


@pytest.fixture()
def client(tmp_path):
    """Provide an isolated Flask test client with a fresh temporary local JSON DB."""
    test_db_path = tmp_path / "test_db.json"
    db.backend = LocalJsonBackend(str(test_db_path))
    seed_if_empty(db)

    flask_app = create_app(auto_seed=False)
    flask_app.config["TESTING"] = True
    with flask_app.test_client() as test_client:
        yield test_client


def login_as(client, email, password):
    return client.post(
        "/login",
        data={"email": email, "password": password},
        follow_redirects=True,
    )


def test_homepage_and_health(client):
    res = client.get("/")
    assert res.status_code == 200
    assert b"TailorBooking" in res.data

    health = client.get("/health")
    assert health.status_code == 200
    assert health.get_json()["status"] == "healthy"


def test_customer_registration_booking_measurements_and_feedback(client):
    # Register a new customer
    res = client.post(
        "/register",
        data={
            "name": "Kiran Rao",
            "email": "kiran@example.com",
            "phone": "+91-9900011223",
            "address": "12 MG Road, Bengaluru",
            "password": "Password123",
            "confirm_password": "Password123",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Welcome, Kiran Rao" in res.data

    # Save a measurement profile
    res_m = client.post(
        "/customer/measurements/save",
        data={
            "profile_name": "Kiran Suit Fit",
            "garment_type": "Custom Suit (2-Piece / 3-Piece)",
            "unit": "inches",
            "chest": "41",
            "waist": "35",
            "shoulder": "18.5",
        },
        follow_redirects=True,
    )
    assert res_m.status_code == 200
    assert b"Kiran Suit Fit" in res_m.data

    # Book an appointment
    res_b = client.post(
        "/customer/appointments/book",
        data={
            "garment_type": "Custom Suit (2-Piece / 3-Piece)",
            "service_type": "New Custom Stitch",
            "appointment_date": "2026-12-25",
            "time_slot": "11:00 AM - 12:00 PM",
            "fabric_details": "Charcoal Merino Wool",
            "delivery_method": "Home Delivery",
            "delivery_address": "12 MG Road, Bengaluru",
            "notes": "Two-button slim lapel",
        },
        follow_redirects=True,
    )
    assert res_b.status_code == 200
    assert b"Booking Confirmed" in res_b.data
    assert b"Charcoal Merino Wool" in res_b.data

    # Verify customer cannot access Admin dashboard
    res_forbidden = client.get("/admin/dashboard", follow_redirects=True)
    assert b"You do not have permission" in res_forbidden.data

    # Submit feedback
    res_fb = client.post(
        "/customer/feedback/submit",
        data={"rating": "5", "comment": "Super smooth booking experience!"},
        follow_redirects=True,
    )
    assert res_fb.status_code == 200
    assert b"Super smooth booking experience!" in res_fb.data


def test_admin_assigns_order_and_tailor_updates_progress(client):
    # Admin logs in
    res_admin = login_as(client, "admin@tailorbooking.com", "Admin@123")
    assert res_admin.status_code == 200
    assert b"Admin Control Center" in res_admin.data

    # Admin assigns ORD-3002 to Tailor Meera (USR-TAILOR02)
    res_assign = client.post(
        "/admin/orders/ORD-3002/assign",
        data={
            "tailor_id": "USR-TAILOR02",
            "price": "3500",
            "expected_delivery_date": "2026-12-28",
        },
        follow_redirects=True,
    )
    assert res_assign.status_code == 200
    assert b"ORD-3002 assigned to Tailor Meera Nair" in res_assign.data

    # Admin creates a new tailor
    res_add_t = client.post(
        "/admin/tailors/add",
        data={
            "name": "Suresh Babu",
            "email": "suresh@tailorbooking.com",
            "phone": "+91-9800099999",
            "specialty": "Kurta & Sherwani",
            "experience_years": "7",
            "password": "Tailor@123",
        },
        follow_redirects=True,
    )
    assert res_add_t.status_code == 200
    assert b"Suresh Babu" in res_add_t.data

    client.get("/logout")

    # Tailor Meera logs in and updates ORD-3002
    res_tailor = login_as(client, "meera@tailorbooking.com", "Tailor@123")
    assert res_tailor.status_code == 200
    assert b"ORD-3002" in res_tailor.data

    res_upd = client.post(
        "/tailor/orders/ORD-3002/update",
        data={
            "status": "Quality Check",
            "delivery_status": "Ready for Pickup",
            "expected_delivery_date": "2026-12-28",
            "progress_notes": "Embroidery finished and pressed.",
        },
        follow_redirects=True,
    )
    assert res_upd.status_code == 200
    assert b"Quality Check" in res_upd.data

    # Tailor updates customer measurement MSR-1002
    res_meas = client.post(
        "/tailor/measurements/MSR-1002/update",
        data={
            "chest": "36.5",
            "waist": "30",
            "custom_notes": "Adjusted armhole by 0.5 inch after trial",
        },
        follow_redirects=True,
    )
    assert res_meas.status_code == 200
    assert b"updated by Tailor Meera Nair" in res_meas.data

    # Order detail page shows timeline & measurement
    res_detail = client.get("/orders/ORD-3002")
    assert res_detail.status_code == 200
    assert b"Embroidery finished and pressed." in res_detail.data


def test_dynamodb_serialization_and_aws_sns_integration(tmp_path, monkeypatch):
    # Verify float -> Decimal and Decimal -> float/int conversion for DynamoDB
    payload = {"price": 1499.50, "items": [{"qty": 2, "weight": 0.75}]}
    dynamo_ready = _to_dynamodb_safe(payload)
    restored = _from_dynamodb_safe(dynamo_ready)
    assert restored == payload

    # Verify AWS SNS publish path with mocked boto3 client
    db.backend = LocalJsonBackend(str(tmp_path / "sns_db.json"))
    mock_sns = MagicMock()
    mock_sns.publish.return_value = {"MessageId": "sns-msg-12345"}

    monkeypatch.setattr(Config, "STORAGE_MODE", "aws")
    monkeypatch.setattr(Config, "SNS_TOPIC_ARN", "arn:aws:sns:ap-south-1:123456789012:TailorBookingNotifications")

    ns = NotificationService(sns_client=mock_sns)
    record = ns.send_notification(
        user_id="USR-CUST0001",
        recipient_email="arjun@example.com",
        subject="Booking Confirmed: APT-9999",
        message="Your fitting is confirmed.",
    )

    mock_sns.publish.assert_called_once()
    assert record["channel"] == "AWS_SNS"
    assert record["sns_message_id"] == "sns-msg-12345"
