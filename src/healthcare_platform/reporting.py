"""Operational reporting: volumes, utilisation, revenue, schedules."""
from collections import Counter, defaultdict

from .models import Invoice
from .utils import time_to_minutes


class ReportingService:
    def __init__(self, store):
        self.store = store

    def summary(self):
        appointments = self.store.all("appointments")
        invoices = [Invoice.from_dict(r) for r in self.store.all("invoices")]
        return {
            "patients": self.store.count("patients"),
            "providers": self.store.count("providers"),
            "clinics": self.store.count("clinics"),
            "appointments": len(appointments),
            "appointments_by_status": dict(Counter(a["status"] for a in appointments)),
            "waitlist_waiting": sum(1 for w in self.store.all("waitlist")
                                    if w["status"] == "waiting"),
            "invoices": len(invoices),
            "revenue_collected_cents": sum(i.paid_cents for i in invoices),
            "outstanding_cents": sum(i.balance_cents for i in invoices
                                     if i.status in ("unpaid", "partial")),
            "notifications": self.store.count("notifications"),
            "audit_entries": self.store.count("audit"),
        }

    def daily_schedule(self, date_str, clinic_id=None):
        rows = [a for a in self.store.all("appointments") if a["date"] == date_str]
        if clinic_id:
            rows = [a for a in rows if a["clinic_id"] == clinic_id]
        patients = {p["id"]: p["name"] for p in self.store.all("patients")}
        providers = {p["id"]: p["name"] for p in self.store.all("providers")}
        schedule = []
        for row in sorted(rows, key=lambda r: r["start"]):
            entry = dict(row)
            entry["patient_name"] = patients.get(row["patient_id"], "?")
            entry["provider_name"] = providers.get(row["provider_id"], "?")
            schedule.append(entry)
        return schedule

    def provider_utilization(self, date_str):
        """Booked minutes vs available minutes per provider for one day."""
        from .validation import validate_date
        weekday = str(validate_date(date_str).weekday())
        result = {}
        for provider in self.store.all("providers"):
            available = sum(time_to_minutes(w[1]) - time_to_minutes(w[0])
                            for w in provider["availability"].get(weekday, []))
            booked = sum(time_to_minutes(a["end"]) - time_to_minutes(a["start"])
                         for a in self.store.all("appointments")
                         if a["provider_id"] == provider["id"]
                         and a["date"] == date_str
                         and a["status"] in ("scheduled", "checked_in", "completed"))
            result[provider["id"]] = {
                "provider_name": provider["name"],
                "available_minutes": available,
                "booked_minutes": booked,
                "utilization_percent": round(100.0 * booked / available, 1) if available else 0.0,
            }
        return result

    def specialty_demand(self):
        providers = {p["id"]: p["specialty"] for p in self.store.all("providers")}
        counter = Counter(providers.get(a["provider_id"], "unknown")
                          for a in self.store.all("appointments")
                          if a["status"] != "cancelled")
        return dict(counter.most_common())

    def revenue_by_status(self):
        totals = defaultdict(int)
        for record in self.store.all("invoices"):
            invoice = Invoice.from_dict(record)
            totals[invoice.status] += invoice.total_cents
        return dict(totals)

    def no_show_rate(self):
        rows = [a for a in self.store.all("appointments")
                if a["status"] in ("completed", "no_show")]
        if not rows:
            return 0.0
        return round(sum(1 for a in rows if a["status"] == "no_show") / len(rows), 4)

    def busiest_days(self, limit=5):
        counter = Counter(a["date"] for a in self.store.all("appointments")
                          if a["status"] != "cancelled")
        return [{"date": day, "appointments": count}
                for day, count in counter.most_common(limit)]
