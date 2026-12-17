import logging
import boto3
from botocore.exceptions import BotoCoreError, ClientError

from config import Config
from services.db import db

logger = logging.getLogger(__name__)


class NotificationService:
    """Sends notifications via Amazon SNS in AWS mode and logs them in DynamoDB/local DB."""

    def __init__(self, sns_client=None):
        self._sns_client = sns_client

    @property
    def sns_client(self):
        if self._sns_client is None and Config.STORAGE_MODE == "aws":
            self._sns_client = boto3.client("sns", region_name=Config.AWS_REGION)
        return self._sns_client

    def send_notification(
        self,
        user_id: str,
        subject: str,
        message: str,
        recipient_email: str = "",
        recipient_phone: str = "",
    ) -> dict:
        """
        Publish a notification to Amazon SNS (when STORAGE_MODE=aws)
        and store a notification record so users can also view it in their dashboard.
        """
        channel = "LOCAL_SIMULATED"
        sns_message_id = ""

        if Config.STORAGE_MODE == "aws" and Config.SNS_TOPIC_ARN:
            try:
                client = self.sns_client
                response = client.publish(
                    TopicArn=Config.SNS_TOPIC_ARN,
                    Subject=subject[:100],
                    Message=(
                        f"{message}\n\n"
                        f"Recipient: {recipient_email or recipient_phone or user_id}"
                    ),
                )
                sns_message_id = response.get("MessageId", "")
                channel = "AWS_SNS"
                logger.info("SNS notification published: %s", sns_message_id)
            except (BotoCoreError, ClientError) as exc:
                channel = "AWS_SNS_FALLBACK"
                logger.warning("SNS publish failed, saved locally: %s", exc)
        else:
            logger.info("[Simulated SNS] To=%s | Subject=%s | %s", recipient_email or user_id, subject, message)

        return db.create_notification(
            {
                "user_id": user_id,
                "recipient_email": recipient_email,
                "subject": subject,
                "message": message,
                "channel": channel,
                "sns_message_id": sns_message_id,
            }
        )


notifier = NotificationService()
