"""
Create all required Amazon DynamoDB tables for TailorBooking.
Run once after configuring AWS credentials or attaching an IAM role on EC2:
    python scripts/setup_dynamodb.py
"""

import os
import sys
import boto3
from botocore.exceptions import ClientError

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from config import Config  # noqa: E402


TABLE_DEFINITIONS = [
    {
        "name": "Users",
        "pk": "user_id",
        "gsis": [{"IndexName": "EmailIndex", "Attr": "email"}],
    },
    {
        "name": "Appointments",
        "pk": "appointment_id",
        "gsis": [{"IndexName": "CustomerIndex", "Attr": "customer_id"}],
    },
    {
        "name": "Measurements",
        "pk": "measurement_id",
        "gsis": [{"IndexName": "CustomerIndex", "Attr": "customer_id"}],
    },
    {
        "name": "Orders",
        "pk": "order_id",
        "gsis": [
            {"IndexName": "CustomerIndex", "Attr": "customer_id"},
            {"IndexName": "TailorIndex", "Attr": "tailor_id"},
        ],
    },
    {
        "name": "Feedback",
        "pk": "feedback_id",
        "gsis": [{"IndexName": "CustomerIndex", "Attr": "customer_id"}],
    },
    {
        "name": "Notifications",
        "pk": "notification_id",
        "gsis": [{"IndexName": "UserIndex", "Attr": "user_id"}],
    },
]


def create_tables():
    dynamodb = boto3.client("dynamodb", region_name=Config.AWS_REGION)
    existing = dynamodb.list_tables().get("TableNames", [])

    for spec in TABLE_DEFINITIONS:
        full_name = f"{Config.DYNAMODB_TABLE_PREFIX}{spec['name']}"
        if full_name in existing:
            print(f"[SKIP] Table '{full_name}' already exists.")
            continue

        attr_defs = [{"AttributeName": spec["pk"], "AttributeType": "S"}]
        gsis = []
        for gsi in spec["gsis"]:
            attr_defs.append({"AttributeName": gsi["Attr"], "AttributeType": "S"})
            gsis.append(
                {
                    "IndexName": gsi["IndexName"],
                    "KeySchema": [{"AttributeName": gsi["Attr"], "KeyType": "HASH"}],
                    "Projection": {"ProjectionType": "ALL"},
                }
            )

        params = {
            "TableName": full_name,
            "AttributeDefinitions": attr_defs,
            "KeySchema": [{"AttributeName": spec["pk"], "KeyType": "HASH"}],
            "BillingMode": "PAY_PER_REQUEST",
        }
        if gsis:
            params["GlobalSecondaryIndexes"] = gsis

        try:
            dynamodb.create_table(**params)
            print(f"[CREATED] Table '{full_name}' is being provisioned...")
            waiter = dynamodb.get_waiter("table_exists")
            waiter.wait(TableName=full_name)
            print(f"[ACTIVE] Table '{full_name}' is ready.")
        except ClientError as exc:
            print(f"[ERROR] Failed creating '{full_name}': {exc}")


if __name__ == "__main__":
    print(f"Setting up DynamoDB tables in region '{Config.AWS_REGION}'...")
    create_tables()
