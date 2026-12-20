"""In-platform notification queue (email/SMS/push are delivery adapters)."""
from .errors import NotFoundError, ValidationError
from .models import Notification
from .utils import new_id, now_iso
from .validation import require_nonempty, validate_choice

CHANNELS = {"in_app", "email", "sms", "push"}


class NotificationService:
    def __init__(self, store):
        self.store = store

    def enqueue(self, recipient_id, subject, body, channel="in_app"):
        validate_choice(channel, CHANNELS, "channel")
        note = Notification(
            id=new_id("ntf"), recipient_id=require_nonempty(recipient_id, "recipient_id"),
            channel=channel, subject=require_nonempty(subject, "subject"),
            body=body or "", created_at=now_iso(),
        )
        return self.store.put("notifications", note.to_dict())

    def list_for(self, recipient_id, unread_only=False):
        rows = [r for r in self.store.all("notifications")
                if r["recipient_id"] == recipient_id]
        if unread_only:
            rows = [r for r in rows if not r["read"]]
        return sorted(rows, key=lambda r: r["created_at"])

    def mark_read(self, notification_id):
        record = self.store.get("notifications", notification_id)
        if not record:
            raise NotFoundError(f"notification not found: {notification_id}")
        record = dict(record)
        record["read"] = True
        return self.store.put("notifications", record)

    def mark_all_read(self, recipient_id):
        count = 0
        for row in self.list_for(recipient_id, unread_only=True):
            self.mark_read(row["id"])
            count += 1
        return count

    def unread_count(self, recipient_id):
        return len(self.list_for(recipient_id, unread_only=True))
