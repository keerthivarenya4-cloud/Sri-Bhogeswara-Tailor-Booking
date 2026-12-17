import json
import os
import threading
import uuid
from datetime import datetime, timezone
from decimal import Decimal
import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from config import Config


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def generate_id(prefix: str) -> str:
    """Generate a short readable unique ID like ORD-A1B2C3D4."""
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def _to_dynamodb_safe(value):
    """Convert Python floats to Decimal recursively for DynamoDB compatibility."""
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: _to_dynamodb_safe(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_to_dynamodb_safe(v) for v in value]
    return value


def _from_dynamodb_safe(value):
    """Convert DynamoDB Decimals back to int/float recursively."""
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    if isinstance(value, dict):
        return {k: _from_dynamodb_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_from_dynamodb_safe(v) for v in value]
    return value


TABLE_SCHEMAS = {
    "Users": {"pk": "user_id", "gsis": {"EmailIndex": "email"}},
    "Appointments": {"pk": "appointment_id", "gsis": {"CustomerIndex": "customer_id"}},
    "Measurements": {"pk": "measurement_id", "gsis": {"CustomerIndex": "customer_id"}},
    "Orders": {
        "pk": "order_id",
        "gsis": {"CustomerIndex": "customer_id", "TailorIndex": "tailor_id"},
    },
    "Feedback": {"pk": "feedback_id", "gsis": {"CustomerIndex": "customer_id"}},
    "Notifications": {"pk": "notification_id", "gsis": {"UserIndex": "user_id"}},
}


class LocalJsonBackend:
    """Thread-safe local JSON storage mirroring DynamoDB table operations."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._lock = threading.Lock()
        self._ensure_file()

    def _ensure_file(self):
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        if not os.path.exists(self.db_path):
            initial = {table: {} for table in TABLE_SCHEMAS}
            with open(self.db_path, "w", encoding="utf-8") as f:
                json.dump(initial, f, indent=2)

    def _read_all(self) -> dict:
        self._ensure_file()
        with open(self.db_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        for table in TABLE_SCHEMAS:
            data.setdefault(table, {})
        return data

    def _write_all(self, data: dict):
        with open(self.db_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def put_item(self, table_name: str, item: dict) -> dict:
        pk = TABLE_SCHEMAS[table_name]["pk"]
        with self._lock:
            data = self._read_all()
            data[table_name][item[pk]] = item
            self._write_all(data)
        return item

    def get_item(self, table_name: str, key_value: str):
        with self._lock:
            data = self._read_all()
            item = data[table_name].get(key_value)
            return dict(item) if item else None

    def scan(self, table_name: str) -> list:
        with self._lock:
            data = self._read_all()
            return [dict(v) for v in data[table_name].values()]

    def query_by_index(self, table_name: str, index_name: str, attr_name: str, attr_value: str) -> list:
        items = self.scan(table_name)
        return [item for item in items if item.get(attr_name) == attr_value]

    def update_item(self, table_name: str, key_value: str, updates: dict):
        pk = TABLE_SCHEMAS[table_name]["pk"]
        with self._lock:
            data = self._read_all()
            item = data[table_name].get(key_value)
            if not item:
                return None
            item.update(updates)
            item[pk] = key_value
            data[table_name][key_value] = item
            self._write_all(data)
            return dict(item)

    def delete_item(self, table_name: str, key_value: str) -> bool:
        with self._lock:
            data = self._read_all()
            if key_value in data[table_name]:
                del data[table_name][key_value]
                self._write_all(data)
                return True
            return False


class DynamoDBBackend:
    """Amazon DynamoDB backend using boto3 (IAM Role / standard AWS credential chain)."""

    def __init__(self, region: str, table_prefix: str):
        self.dynamodb = boto3.resource("dynamodb", region_name=region)
        self.table_prefix = table_prefix

    def _table(self, table_name: str):
        return self.dynamodb.Table(f"{self.table_prefix}{table_name}")

    def put_item(self, table_name: str, item: dict) -> dict:
        safe_item = _to_dynamodb_safe(item)
        self._table(table_name).put_item(Item=safe_item)
        return item

    def get_item(self, table_name: str, key_value: str):
        pk = TABLE_SCHEMAS[table_name]["pk"]
        resp = self._table(table_name).get_item(Key={pk: key_value})
        item = resp.get("Item")
        return _from_dynamodb_safe(item) if item else None

    def scan(self, table_name: str) -> list:
        table = self._table(table_name)
        items = []
        resp = table.scan()
        items.extend(resp.get("Items", []))
        while "LastEvaluatedKey" in resp:
            resp = table.scan(ExclusiveStartKey=resp["LastEvaluatedKey"])
            items.extend(resp.get("Items", []))
        return [_from_dynamodb_safe(i) for i in items]

    def query_by_index(self, table_name: str, index_name: str, attr_name: str, attr_value: str) -> list:
        resp = self._table(table_name).query(
            IndexName=index_name,
            KeyConditionExpression=Key(attr_name).eq(attr_value),
        )
        return [_from_dynamodb_safe(i) for i in resp.get("Items", [])]

    def update_item(self, table_name: str, key_value: str, updates: dict):
        if not updates:
            return self.get_item(table_name, key_value)
        pk = TABLE_SCHEMAS[table_name]["pk"]
        safe_updates = _to_dynamodb_safe(updates)
        expr_parts = []
        expr_names = {}
        expr_values = {}
        for idx, (field, val) in enumerate(safe_updates.items()):
            if field == pk:
                continue
            name_key = f"#f{idx}"
            val_key = f":v{idx}"
            expr_parts.append(f"{name_key} = {val_key}")
            expr_names[name_key] = field
            expr_values[val_key] = val

        if not expr_parts:
            return self.get_item(table_name, key_value)

        try:
            resp = self._table(table_name).update_item(
                Key={pk: key_value},
                UpdateExpression="SET " + ", ".join(expr_parts),
                ExpressionAttributeNames=expr_names,
                ExpressionAttributeValues=expr_values,
                ConditionExpression=f"attribute_exists({pk})",
                ReturnValues="ALL_NEW",
            )
            return _from_dynamodb_safe(resp.get("Attributes"))
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return None
            raise

    def delete_item(self, table_name: str, key_value: str) -> bool:
        pk = TABLE_SCHEMAS[table_name]["pk"]
        self._table(table_name).delete_item(Key={pk: key_value})
        return True


class DatabaseService:
    """High-level domain repository used by all Flask routes."""

    def __init__(self, backend=None):
        if backend is not None:
            self.backend = backend
        elif Config.STORAGE_MODE == "aws":
            self.backend = DynamoDBBackend(
                region=Config.AWS_REGION,
                table_prefix=Config.DYNAMODB_TABLE_PREFIX,
            )
        else:
            self.backend = LocalJsonBackend(Config.LOCAL_DB_PATH)

    # --- Users ---
    def create_user(self, user_data: dict) -> dict:
        item = {
            "user_id": user_data.get("user_id") or generate_id("USR"),
            "name": user_data["name"].strip(),
            "email": user_data["email"].strip().lower(),
            "phone": user_data.get("phone", "").strip(),
            "password_hash": user_data["password_hash"],
            "role": user_data.get("role", "customer"),
            "specialty": user_data.get("specialty", ""),
            "experience_years": user_data.get("experience_years", 0),
            "address": user_data.get("address", ""),
            "is_active": user_data.get("is_active", True),
            "created_at": user_data.get("created_at") or utc_now_iso(),
        }
        return self.backend.put_item("Users", item)

    def get_user_by_id(self, user_id: str):
        return self.backend.get_item("Users", user_id)

    def get_user_by_email(self, email: str):
        results = self.backend.query_by_index(
            "Users", "EmailIndex", "email", email.strip().lower()
        )
        return results[0] if results else None

    def list_users(self, role: str = None) -> list:
        users = self.backend.scan("Users")
        if role:
            users = [u for u in users if u.get("role") == role]
        return sorted(users, key=lambda u: u.get("created_at", ""), reverse=True)

    def update_user(self, user_id: str, updates: dict):
        return self.backend.update_item("Users", user_id, updates)

    # --- Appointments ---
    def create_appointment(self, appt_data: dict) -> dict:
        now = utc_now_iso()
        item = {
            "appointment_id": appt_data.get("appointment_id") or generate_id("APT"),
            "customer_id": appt_data["customer_id"],
            "customer_name": appt_data["customer_name"],
            "customer_email": appt_data.get("customer_email", ""),
            "customer_phone": appt_data.get("customer_phone", ""),
            "garment_type": appt_data["garment_type"],
            "service_type": appt_data.get("service_type", "New Custom Stitch"),
            "appointment_date": appt_data["appointment_date"],
            "time_slot": appt_data["time_slot"],
            "status": appt_data.get("status", "Confirmed"),
            "notes": appt_data.get("notes", ""),
            "linked_order_id": appt_data.get("linked_order_id", ""),
            "created_at": appt_data.get("created_at") or now,
            "updated_at": now,
        }
        return self.backend.put_item("Appointments", item)

    def get_appointment(self, appointment_id: str):
        return self.backend.get_item("Appointments", appointment_id)

    def list_appointments(self, customer_id: str = None) -> list:
        if customer_id:
            items = self.backend.query_by_index(
                "Appointments", "CustomerIndex", "customer_id", customer_id
            )
        else:
            items = self.backend.scan("Appointments")
        return sorted(items, key=lambda a: a.get("created_at", ""), reverse=True)

    def update_appointment(self, appointment_id: str, updates: dict):
        updates["updated_at"] = utc_now_iso()
        return self.backend.update_item("Appointments", appointment_id, updates)

    # --- Measurements ---
    def create_measurement(self, meas_data: dict) -> dict:
        now = utc_now_iso()
        item = {
            "measurement_id": meas_data.get("measurement_id") or generate_id("MSR"),
            "customer_id": meas_data["customer_id"],
            "customer_name": meas_data.get("customer_name", ""),
            "profile_name": meas_data.get("profile_name", "Default Profile"),
            "garment_type": meas_data["garment_type"],
            "unit": meas_data.get("unit", "inches"),
            "chest": meas_data.get("chest", ""),
            "waist": meas_data.get("waist", ""),
            "hip": meas_data.get("hip", ""),
            "shoulder": meas_data.get("shoulder", ""),
            "sleeve_length": meas_data.get("sleeve_length", ""),
            "garment_length": meas_data.get("garment_length", ""),
            "neck": meas_data.get("neck", ""),
            "inseam": meas_data.get("inseam", ""),
            "custom_notes": meas_data.get("custom_notes", ""),
            "updated_by": meas_data.get("updated_by", meas_data.get("customer_name", "")),
            "created_at": meas_data.get("created_at") or now,
            "updated_at": now,
        }
        return self.backend.put_item("Measurements", item)

    def get_measurement(self, measurement_id: str):
        return self.backend.get_item("Measurements", measurement_id)

    def list_measurements(self, customer_id: str = None) -> list:
        if customer_id:
            items = self.backend.query_by_index(
                "Measurements", "CustomerIndex", "customer_id", customer_id
            )
        else:
            items = self.backend.scan("Measurements")
        return sorted(items, key=lambda m: m.get("updated_at", ""), reverse=True)

    def update_measurement(self, measurement_id: str, updates: dict):
        updates["updated_at"] = utc_now_iso()
        return self.backend.update_item("Measurements", measurement_id, updates)

    # --- Orders ---
    def create_order(self, order_data: dict) -> dict:
        now = utc_now_iso()
        status = order_data.get("status", "Pending")
        timeline = order_data.get("timeline") or [
            {
                "timestamp": now,
                "status": status,
                "note": "Order created",
                "updated_by": order_data.get("created_by", order_data["customer_name"]),
            }
        ]
        item = {
            "order_id": order_data.get("order_id") or generate_id("ORD"),
            "appointment_id": order_data.get("appointment_id", ""),
            "customer_id": order_data["customer_id"],
            "customer_name": order_data["customer_name"],
            "tailor_id": order_data.get("tailor_id", ""),
            "tailor_name": order_data.get("tailor_name", "Unassigned"),
            "measurement_id": order_data.get("measurement_id", ""),
            "garment_type": order_data["garment_type"],
            "fabric_details": order_data.get("fabric_details", ""),
            "style_notes": order_data.get("style_notes", ""),
            "price": float(order_data.get("price", 0)),
            "status": status,
            "progress_percent": int(order_data.get("progress_percent", self._status_to_progress(status))),
            "progress_notes": order_data.get("progress_notes", "Order received at TailorBooking."),
            "delivery_status": order_data.get("delivery_status", "Scheduled"),
            "expected_delivery_date": order_data.get("expected_delivery_date", ""),
            "delivery_method": order_data.get("delivery_method", "Home Delivery"),
            "delivery_address": order_data.get("delivery_address", ""),
            "timeline": timeline,
            "created_at": order_data.get("created_at") or now,
            "updated_at": now,
        }
        return self.backend.put_item("Orders", item)

    @staticmethod
    def _status_to_progress(status: str) -> int:
        mapping = {
            "Pending": 10,
            "Assigned": 25,
            "Cutting": 45,
            "Stitching": 65,
            "Quality Check": 80,
            "Ready for Delivery": 90,
            "Delivered": 100,
        }
        return mapping.get(status, 15)

    def get_order(self, order_id: str):
        return self.backend.get_item("Orders", order_id)

    def list_orders(self, customer_id: str = None, tailor_id: str = None) -> list:
        if customer_id:
            items = self.backend.query_by_index(
                "Orders", "CustomerIndex", "customer_id", customer_id
            )
        elif tailor_id:
            items = self.backend.query_by_index(
                "Orders", "TailorIndex", "tailor_id", tailor_id
            )
        else:
            items = self.backend.scan("Orders")
        return sorted(items, key=lambda o: o.get("created_at", ""), reverse=True)

    def update_order(self, order_id: str, updates: dict, actor_name: str = "System", note: str = ""):
        existing = self.get_order(order_id)
        if not existing:
            return None
        now = utc_now_iso()
        updates["updated_at"] = now

        if "status" in updates and "progress_percent" not in updates:
            updates["progress_percent"] = self._status_to_progress(updates["status"])

        timeline = list(existing.get("timeline", []))
        if "status" in updates or "delivery_status" in updates or note:
            timeline.append(
                {
                    "timestamp": now,
                    "status": updates.get("status", existing.get("status")),
                    "note": note or updates.get("progress_notes") or f"Updated by {actor_name}",
                    "updated_by": actor_name,
                }
            )
            updates["timeline"] = timeline

        return self.backend.update_item("Orders", order_id, updates)

    # --- Feedback ---
    def create_feedback(self, fb_data: dict) -> dict:
        item = {
            "feedback_id": fb_data.get("feedback_id") or generate_id("FDB"),
            "customer_id": fb_data["customer_id"],
            "customer_name": fb_data["customer_name"],
            "order_id": fb_data.get("order_id", ""),
            "tailor_name": fb_data.get("tailor_name", ""),
            "rating": int(fb_data["rating"]),
            "comment": fb_data["comment"].strip(),
            "admin_reply": fb_data.get("admin_reply", ""),
            "status": fb_data.get("status", "Published"),
            "created_at": fb_data.get("created_at") or utc_now_iso(),
        }
        return self.backend.put_item("Feedback", item)

    def list_feedback(self, customer_id: str = None, only_published: bool = False) -> list:
        if customer_id:
            items = self.backend.query_by_index(
                "Feedback", "CustomerIndex", "customer_id", customer_id
            )
        else:
            items = self.backend.scan("Feedback")
        if only_published:
            items = [f for f in items if f.get("status") == "Published"]
        return sorted(items, key=lambda f: f.get("created_at", ""), reverse=True)

    def update_feedback(self, feedback_id: str, updates: dict):
        return self.backend.update_item("Feedback", feedback_id, updates)

    # --- Notifications ---
    def create_notification(self, notif_data: dict) -> dict:
        item = {
            "notification_id": notif_data.get("notification_id") or generate_id("NTF"),
            "user_id": notif_data["user_id"],
            "recipient_email": notif_data.get("recipient_email", ""),
            "subject": notif_data["subject"],
            "message": notif_data["message"],
            "channel": notif_data.get("channel", "LOCAL_SIMULATED"),
            "sns_message_id": notif_data.get("sns_message_id", ""),
            "is_read": False,
            "created_at": utc_now_iso(),
        }
        return self.backend.put_item("Notifications", item)

    def list_notifications(self, user_id: str = None) -> list:
        if user_id:
            items = self.backend.query_by_index(
                "Notifications", "UserIndex", "user_id", user_id
            )
        else:
            items = self.backend.scan("Notifications")
        return sorted(items, key=lambda n: n.get("created_at", ""), reverse=True)


db = DatabaseService()
