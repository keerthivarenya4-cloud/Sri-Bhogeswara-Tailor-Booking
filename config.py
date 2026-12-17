import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Application configuration loaded from environment variables."""

    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "tailorbooking-dev-secret-key-2026")
    DEBUG = os.getenv("FLASK_DEBUG", "False").lower() in ("true", "1", "yes")
    PORT = int(os.getenv("PORT", "5000"))

    # 'local' uses a local JSON database; 'aws' uses Amazon DynamoDB + SNS
    STORAGE_MODE = os.getenv("STORAGE_MODE", "local").lower()

    # AWS Settings
    AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
    DYNAMODB_TABLE_PREFIX = os.getenv("DYNAMODB_TABLE_PREFIX", "TailorBooking_")
    SNS_TOPIC_ARN = os.getenv("SNS_TOPIC_ARN", "")

    # Local JSON database path (used when STORAGE_MODE == 'local')
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    LOCAL_DB_PATH = os.getenv(
        "LOCAL_DB_PATH",
        os.path.join(BASE_DIR, "local_data", "db.json"),
    )

    # Order workflow constants
    ORDER_STATUSES = [
        "Pending",
        "Assigned",
        "Cutting",
        "Stitching",
        "Quality Check",
        "Ready for Delivery",
        "Delivered",
    ]

    DELIVERY_STATUSES = [
        "Not Scheduled",
        "Scheduled",
        "Ready for Pickup",
        "Out for Delivery",
        "Delivered",
    ]

    APPOINTMENT_STATUSES = [
        "Confirmed",
        "Pending",
        "Rescheduled",
        "Completed",
        "Cancelled",
    ]

    GARMENT_TYPES = [
        "Custom Suit (2-Piece / 3-Piece)",
        "Formal Shirt",
        "Trousers / Chinos",
        "Sherwani / Ethnic Wear",
        "Kurta & Pajama",
        "Blazer / Jacket",
        "Saree Blouse / Lehenga",
        "Dress / Gown",
        "Alterations & Repairs",
    ]

    TIME_SLOTS = [
        "10:00 AM - 11:00 AM",
        "11:00 AM - 12:00 PM",
        "12:00 PM - 01:00 PM",
        "02:00 PM - 03:00 PM",
        "03:00 PM - 04:00 PM",
        "04:00 PM - 05:00 PM",
        "05:00 PM - 06:00 PM",
    ]
