import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

from support import MONDAY, book_default, make_platform
from healthcare_platform import Api, HealthcarePlatform
from healthcare_platform.cli import main as cli_main


class ReportingSearchAuditTests(unittest.TestCase):
    def setUp(self):
        self.ctx = make_platform()
        self.platform = self.ctx["platform"]
        self.appointment = book_default(self.ctx)

    def test_summary_counts(self):
        summary = self.platform.reporting.summary()
        self.assertEqual(summary["patients"], 3)
        self.assertEqual(summary["providers"], 2)
        self.assertEqual(summary["appointments"], 1)
        self.assertEqual(summary["appointments_by_status"], {"scheduled": 1})

    def test_daily_schedule_names(self):
        rows = self.platform.reporting.daily_schedule(MONDAY)
        self.assertEqual(rows[0]["patient_name"], "Omar Adel")
        self.assertEqual(rows[0]["provider_name"], "Dr. Layla Hassan")

    def test_provider_utilization(self):
        report = self.platform.reporting.provider_utilization(MONDAY)
        layla = report[self.ctx["layla"]["id"]]
        self.assertEqual(layla["booked_minutes"], 30)
        self.assertEqual(layla["available_minutes"], 480)
        self.assertEqual(layla["utilization_percent"], 6.2)

    def test_specialty_demand(self):
        self.assertEqual(self.platform.reporting.specialty_demand(),
                         {"cardiology": 1})

    def test_no_show_rate(self):
        self.assertEqual(self.platform.reporting.no_show_rate(), 0.0)
        self.platform.appointments.mark_no_show(self.appointment["id"])
        self.assertEqual(self.platform.reporting.no_show_rate(), 1.0)

    def test_busiest_days(self):
        days = self.platform.reporting.busiest_days()
        self.assertEqual(days[0], {"date": MONDAY, "appointments": 1})

    def test_search_all(self):
        result = self.platform.search.search_all("layla")
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["items"][0]["kind"], "provider")

    def test_search_empty_query(self):
        self.assertEqual(self.platform.search.search_all("")["total"], 0)

    def test_providers_by_specialty_and_city(self):
        rows = self.platform.search.providers_by_specialty_and_city(
            "cardiology", "Cairo")
        self.assertEqual(len(rows), 1)
        self.assertEqual(self.platform.search.providers_by_specialty_and_city(
            "cardiology", "Luxor"), [])

    def test_audit_trail_records_actions(self):
        actions = [row["action"] for row in self.platform.audit.list()]
        self.assertIn("patient.register", actions)
        self.assertIn("appointment.book", actions)

    def test_notifications_mark_read(self):
        notes = self.platform.notifications.list_for(self.ctx["omar"]["id"])
        self.platform.notifications.mark_read(notes[0]["id"])
        self.assertEqual(self.platform.notifications.unread_count(
            self.ctx["omar"]["id"]), 0)

    def test_revenue_reporting(self):
        result = self.platform.complete_visit(self.appointment["id"])
        self.platform.billing.pay(result["invoice"]["id"], 15000)
        summary = self.platform.reporting.summary()
        self.assertEqual(summary["revenue_collected_cents"], 15000)
        self.assertEqual(summary["outstanding_cents"], 0)


class PersistenceTests(unittest.TestCase):
    def test_save_and_load_round_trip(self):
        ctx = make_platform()
        platform = ctx["platform"]
        book_default(ctx)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "data.json")
            platform.save(path)
            restored = HealthcarePlatform(path=path)
            self.assertEqual(len(restored.patients.list()), 3)
            self.assertEqual(len(restored.appointments.list()), 1)
            self.assertEqual(restored.reporting.summary()["providers"], 2)

    def test_seed_demo(self):
        platform = HealthcarePlatform()
        ids = platform.seed_demo()
        self.assertEqual(len(ids["patients"]), 3)
        self.assertEqual(len(ids["appointments"]), 3)
        self.assertEqual(platform.reporting.summary()["clinics"], 2)


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.ctx = make_platform()
        self.api = Api(self.ctx["platform"])

    def test_health(self):
        status, body = self.api.handle("GET", "/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")

    def test_create_and_get_patient(self):
        status, body = self.api.handle(
            "POST", "/patients", {"name": "Nour", "email": "nour@example.com"})
        self.assertEqual(status, 201)
        status, fetched = self.api.handle("GET", f"/patients/{body['id']}")
        self.assertEqual(status, 200)
        self.assertEqual(fetched["name"], "Nour")

    def test_validation_error_status(self):
        status, body = self.api.handle(
            "POST", "/patients", {"name": "Bad", "email": "nope"})
        self.assertEqual(status, 400)
        self.assertEqual(body["code"], "validation_error")

    def test_not_found_status(self):
        status, _ = self.api.handle("GET", "/patients/pat-missing")
        self.assertEqual(status, 404)

    def test_unknown_route(self):
        status, body = self.api.handle("GET", "/spaceships")
        self.assertEqual(status, 404)
        self.assertEqual(body["code"], "no_route")

    def test_book_via_api_and_conflict(self):
        payload = {
            "patient_id": self.ctx["omar"]["id"],
            "provider_id": self.ctx["layla"]["id"],
            "clinic_id": self.ctx["clinic"]["id"],
            "date": MONDAY, "start": "10:00", "reason": "checkup",
        }
        status, body = self.api.handle("POST", "/appointments", payload)
        self.assertEqual(status, 201)
        payload["patient_id"] = self.ctx["mona"]["id"]
        status, body = self.api.handle("POST", "/appointments", payload)
        self.assertEqual(status, 409)

    def test_slots_via_api_query_string(self):
        status, body = self.api.handle(
            "GET", f"/providers/{self.ctx['layla']['id']}/slots?date={MONDAY}")
        self.assertEqual(status, 200)
        self.assertEqual(len(body["items"]), 16)

    def test_intake_and_insurance_via_api(self):
        status, body = self.api.handle(
            "POST", "/intake", {"symptoms": ["chest_pain"]})
        self.assertEqual(body["urgency"], "emergency")
        status, body = self.api.handle(
            "POST", "/insurance/estimate",
            {"plan": "premium", "charge_cents": 10000})
        self.assertEqual(body["patient_pays_cents"], 975)

    def test_search_via_api(self):
        status, body = self.api.handle("GET", "/search", query={"q": "omar"})
        self.assertEqual(status, 200)
        self.assertGreaterEqual(body["total"], 1)


class CliTests(unittest.TestCase):
    def run_cli(self, argv):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = cli_main(argv)
        return code, buffer.getvalue()

    def test_demo_command(self):
        code, output = self.run_cli(["demo"])
        self.assertEqual(code, 0)
        payload = json.loads(output)
        self.assertEqual(payload["summary"]["patients"], 3)
        self.assertEqual(payload["invoice"]["status"], "paid")

    def test_seed_stats_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "db.json")
            code, _ = self.run_cli(["--db", path, "seed"])
            self.assertEqual(code, 0)
            code, output = self.run_cli(["--db", path, "stats"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(output)["appointments"], 3)

    def test_intake_command(self):
        code, output = self.run_cli(["intake", "cough,headache", "--pain", "3"])
        self.assertEqual(code, 0)
        self.assertIn("urgency", json.loads(output))

    def test_add_patient_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "db.json")
            code, output = self.run_cli(
                ["--db", path, "add-patient", "Nour Ali", "nour@example.com"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(output)["name"], "Nour Ali")


if __name__ == "__main__":
    unittest.main()
