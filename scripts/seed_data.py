"""
Seed sample users (Admin, Tailors, Customers), measurements, appointments, orders, and feedback.
Works in both STORAGE_MODE=local and STORAGE_MODE=aws.

Usage:
    python scripts/seed_data.py
"""

import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from services.auth import hash_password  # noqa: E402
from services.db import DatabaseService  # noqa: E402


def seed_if_empty(database: DatabaseService = None):
    target_db = database or DatabaseService()
    if target_db.list_users():
        return False

    today = datetime.now()
    fmt = "%Y-%m-%d"

    # 1. Users: 1 Admin, 2 Tailors, 2 Customers
    admin = target_db.create_user(
        {
            "user_id": "USR-ADMIN001",
            "name": "Ananya Sharma",
            "email": "admin@tailorbooking.com",
            "phone": "+91-9800000001",
            "password_hash": hash_password("Admin@123"),
            "role": "admin",
            "address": "TailorBooking HQ, MG Road, Bengaluru",
        }
    )

    tailor1 = target_db.create_user(
        {
            "user_id": "USR-TAILOR01",
            "name": "Rajesh Verma",
            "email": "rajesh@tailorbooking.com",
            "phone": "+91-9800000011",
            "password_hash": hash_password("Tailor@123"),
            "role": "tailor",
            "specialty": "Bespoke Suits, Blazers & Formal Shirts",
            "experience_years": 12,
        }
    )

    tailor2 = target_db.create_user(
        {
            "user_id": "USR-TAILOR02",
            "name": "Meera Nair",
            "email": "meera@tailorbooking.com",
            "phone": "+91-9800000012",
            "password_hash": hash_password("Tailor@123"),
            "role": "tailor",
            "specialty": "Ethnic Wear, Sherwani & Designer Blouses",
            "experience_years": 9,
        }
    )

    cust1 = target_db.create_user(
        {
            "user_id": "USR-CUST0001",
            "name": "Arjun Mehta",
            "email": "arjun@example.com",
            "phone": "+91-9811112233",
            "password_hash": hash_password("Customer@123"),
            "role": "customer",
            "address": "42 Indiranagar 2nd Stage, Bengaluru",
        }
    )

    cust2 = target_db.create_user(
        {
            "user_id": "USR-CUST0002",
            "name": "Priya Kulkarni",
            "email": "priya@example.com",
            "phone": "+91-9822223344",
            "password_hash": hash_password("Customer@123"),
            "role": "customer",
            "address": "18 Koramangala 4th Block, Bengaluru",
        }
    )

    # 2. Measurements
    m1 = target_db.create_measurement(
        {
            "measurement_id": "MSR-1001",
            "customer_id": cust1["user_id"],
            "customer_name": cust1["name"],
            "profile_name": "Arjun Formal Suit Fit",
            "garment_type": "Custom Suit (2-Piece / 3-Piece)",
            "unit": "inches",
            "chest": "40",
            "waist": "34",
            "hip": "39",
            "shoulder": "18",
            "sleeve_length": "25",
            "garment_length": "30",
            "neck": "15.5",
            "inseam": "31",
            "custom_notes": "Slim-tapered trouser cut, single-breasted 2-button jacket.",
            "updated_by": tailor1["name"],
        }
    )

    m2 = target_db.create_measurement(
        {
            "measurement_id": "MSR-1002",
            "customer_id": cust2["user_id"],
            "customer_name": cust2["name"],
            "profile_name": "Priya Festive Ethnic Fit",
            "garment_type": "Saree Blouse / Lehenga",
            "unit": "inches",
            "chest": "36",
            "waist": "30",
            "hip": "38",
            "shoulder": "14.5",
            "sleeve_length": "11",
            "garment_length": "15",
            "neck": "14",
            "inseam": "",
            "custom_notes": "Boat neck front, deep V-back with tassel tie.",
            "updated_by": cust2["name"],
        }
    )

    # 3. Appointments
    apt1_date = (today + timedelta(days=1)).strftime(fmt)
    apt2_date = (today + timedelta(days=3)).strftime(fmt)

    apt1 = target_db.create_appointment(
        {
            "appointment_id": "APT-2001",
            "customer_id": cust1["user_id"],
            "customer_name": cust1["name"],
            "customer_email": cust1["email"],
            "customer_phone": cust1["phone"],
            "garment_type": "Custom Suit (2-Piece / 3-Piece)",
            "service_type": "New Custom Stitch",
            "appointment_date": apt1_date,
            "time_slot": "11:00 AM - 12:00 PM",
            "status": "Confirmed",
            "notes": "Navy Italian wool suit for convocation.",
            "linked_order_id": "ORD-3001",
        }
    )

    apt2 = target_db.create_appointment(
        {
            "appointment_id": "APT-2002",
            "customer_id": cust2["user_id"],
            "customer_name": cust2["name"],
            "customer_email": cust2["email"],
            "customer_phone": cust2["phone"],
            "garment_type": "Saree Blouse / Lehenga",
            "service_type": "Custom Embroidery & Stitch",
            "appointment_date": apt2_date,
            "time_slot": "03:00 PM - 04:00 PM",
            "status": "Confirmed",
            "notes": "Silk embroidered blouse for family wedding.",
            "linked_order_id": "ORD-3002",
        }
    )

    # 4. Orders
    target_db.create_order(
        {
            "order_id": "ORD-3001",
            "appointment_id": apt1["appointment_id"],
            "customer_id": cust1["user_id"],
            "customer_name": cust1["name"],
            "tailor_id": tailor1["user_id"],
            "tailor_name": tailor1["name"],
            "measurement_id": m1["measurement_id"],
            "garment_type": "Custom Suit (2-Piece / 3-Piece)",
            "fabric_details": "Raymond Super 120s Midnight Navy Wool",
            "style_notes": "Notch lapel, double vent, satin lining",
            "price": 8500,
            "status": "Stitching",
            "progress_percent": 65,
            "progress_notes": "Jacket canvas and lapel stitching in progress.",
            "delivery_status": "Scheduled",
            "expected_delivery_date": (today + timedelta(days=5)).strftime(fmt),
            "delivery_method": "Home Delivery",
            "delivery_address": cust1["address"],
            "created_by": admin["name"],
        }
    )

    target_db.create_order(
        {
            "order_id": "ORD-3002",
            "appointment_id": apt2["appointment_id"],
            "customer_id": cust2["user_id"],
            "customer_name": cust2["name"],
            "tailor_id": "",
            "tailor_name": "Unassigned",
            "measurement_id": m2["measurement_id"],
            "garment_type": "Saree Blouse / Lehenga",
            "fabric_details": "Raw Crimson Banarasi Silk",
            "style_notes": "Gold zari border finish on sleeves",
            "price": 3200,
            "status": "Pending",
            "progress_percent": 10,
            "progress_notes": "Order received. Waiting for admin to assign tailor.",
            "delivery_status": "Scheduled",
            "expected_delivery_date": (today + timedelta(days=8)).strftime(fmt),
            "delivery_method": "Store Pickup",
            "delivery_address": cust2["address"],
            "created_by": cust2["name"],
        }
    )

    target_db.create_order(
        {
            "order_id": "ORD-3003",
            "appointment_id": "",
            "customer_id": cust1["user_id"],
            "customer_name": cust1["name"],
            "tailor_id": tailor1["user_id"],
            "tailor_name": tailor1["name"],
            "measurement_id": m1["measurement_id"],
            "garment_type": "Formal Shirt",
            "fabric_details": "Egyptian Giza White Cotton",
            "style_notes": "Spread collar, French cuffs",
            "price": 1800,
            "status": "Delivered",
            "progress_percent": 100,
            "progress_notes": "Delivered and verified by customer.",
            "delivery_status": "Delivered",
            "expected_delivery_date": (today - timedelta(days=2)).strftime(fmt),
            "delivery_method": "Home Delivery",
            "delivery_address": cust1["address"],
            "created_by": admin["name"],
        }
    )

    # 5. Feedback
    target_db.create_feedback(
        {
            "feedback_id": "FDB-4001",
            "customer_id": cust1["user_id"],
            "customer_name": cust1["name"],
            "order_id": "ORD-3003",
            "tailor_name": tailor1["name"],
            "rating": 5,
            "comment": "Impeccable fit on the Giza cotton shirt and punctual home delivery!",
            "admin_reply": "Thank you Arjun! Looking forward to delivering your navy suit next.",
            "status": "Published",
        }
    )

    target_db.create_feedback(
        {
            "feedback_id": "FDB-4002",
            "customer_id": cust2["user_id"],
            "customer_name": cust2["name"],
            "order_id": "ORD-3002",
            "tailor_name": tailor2["name"],
            "rating": 5,
            "comment": "Booking my bridal blouse consultation took less than 2 minutes and I got instant confirmation.",
            "admin_reply": "Glad you loved the experience, Priya!",
            "status": "Published",
        }
    )

    # 6. Initial Notifications
    target_db.create_notification(
        {
            "user_id": cust1["user_id"],
            "recipient_email": cust1["email"],
            "subject": "Booking Confirmed: APT-2001",
            "message": f"Your appointment APT-2001 for Custom Suit is confirmed for {apt1_date} at 11:00 AM - 12:00 PM.",
            "channel": "LOCAL_SIMULATED",
        }
    )

    return True


if __name__ == "__main__":
    created = seed_if_empty()
    if created:
        print("Sample data seeded successfully!")
    else:
        print("Database already contains users; skipping seed.")
