import unittest

from support import make_platform
from healthcare_platform.errors import ConflictError, NotFoundError, ValidationError
from healthcare_platform.validation import validate_email, validate_time
from healthcare_platform.utils import format_money, overlaps, paginate


class PatientTests(unittest.TestCase):
    def setUp(self):
        self.ctx = make_platform()
        self.platform = self.ctx["platform"]

    def test_register_patient(self):
        patient = self.platform.patients.register("Nour Ali", "nour@example.com")
        self.assertTrue(patient["id"].startswith("pat-"))
        self.assertTrue(patient["active"])

    def test_duplicate_email_rejected(self):
        with self.assertRaises(ConflictError):
            self.platform.patients.register("Copy", "omar@example.com")

    def test_invalid_email_rejected(self):
        with self.assertRaises(ValidationError):
            self.platform.patients.register("Bad", "not-an-email")

    def test_invalid_age_rejected(self):
        with self.assertRaises(ValidationError):
            self.platform.patients.register("Old", "old@example.com", age=200)

    def test_invalid_blood_type_rejected(self):
        with self.assertRaises(ValidationError):
            self.platform.patients.register("X", "x@example.com", blood_type="Z+")

    def test_get_missing_patient(self):
        with self.assertRaises(NotFoundError):
            self.platform.patients.get("pat-missing")

    def test_update_patient(self):
        updated = self.platform.patients.update(self.ctx["omar"]["id"], age=35)
        self.assertEqual(updated["age"], 35)

    def test_update_forbidden_field(self):
        with self.assertRaises(ValidationError):
            self.platform.patients.update(self.ctx["omar"]["id"], email="new@example.com")

    def test_deactivate_hides_from_list(self):
        self.platform.patients.deactivate(self.ctx["omar"]["id"])
        names = [p["name"] for p in self.platform.patients.list()]
        self.assertNotIn("Omar Adel", names)
        self.assertEqual(len(self.platform.patients.list(active_only=False)), 3)

    def test_search_patient_by_name(self):
        results = self.platform.patients.search("mona")
        self.assertEqual([r["name"] for r in results], ["Mona Samy"])

    def test_add_allergy_idempotent(self):
        pid = self.ctx["omar"]["id"]
        self.platform.patients.add_allergy(pid, "penicillin")
        record = self.platform.patients.add_allergy(pid, "penicillin")
        self.assertEqual(record["allergies"], ["penicillin"])


class ProviderClinicTests(unittest.TestCase):
    def setUp(self):
        self.ctx = make_platform()
        self.platform = self.ctx["platform"]

    def test_register_provider_default_availability(self):
        provider = self.ctx["layla"]
        self.assertEqual(provider["availability"]["0"], [["09:00", "17:00"]])
        self.assertNotIn("5", provider["availability"])

    def test_unknown_specialty_rejected(self):
        with self.assertRaises(ValidationError):
            self.platform.providers.register("Dr. X", "astrology", "x@example.com")

    def test_provider_unknown_clinic_rejected(self):
        with self.assertRaises(NotFoundError):
            self.platform.providers.register(
                "Dr. X", "general", "x@example.com", clinic_id="cln-missing")

    def test_list_providers_by_specialty(self):
        rows = self.platform.providers.list(specialty="cardiology")
        self.assertEqual([r["name"] for r in rows], ["Dr. Layla Hassan"])

    def test_provider_search_language(self):
        rows = self.platform.providers.search("english")
        self.assertEqual(len(rows), 1)

    def test_set_availability_weekend(self):
        record = self.platform.providers.set_availability(
            self.ctx["layla"]["id"], {"5": [["10:00", "14:00"]]})
        self.assertTrue(self.platform.providers.is_available(
            record["id"], 5, "11:00", "11:30"))
        self.assertFalse(self.platform.providers.is_available(
            record["id"], 0, "11:00", "11:30"))

    def test_invalid_availability_window(self):
        with self.assertRaises(ValidationError):
            self.platform.providers.set_availability(
                self.ctx["layla"]["id"], {"0": [["17:00", "09:00"]]})

    def test_clinic_hours_validation(self):
        with self.assertRaises(ValidationError):
            self.platform.clinics.register("Bad", "Cairo",
                                           open_time="20:00", close_time="08:00")

    def test_clinic_list_by_city(self):
        self.platform.clinics.register("North Clinic", "Giza")
        self.assertEqual(len(self.platform.clinics.list(city="giza")), 1)
        self.assertEqual(len(self.platform.clinics.list(city="Cairo")), 1)

    def test_clinic_open_at(self):
        cid = self.ctx["clinic"]["id"]
        self.assertTrue(self.platform.clinics.is_open_at(cid, "09:00", "10:00"))
        self.assertFalse(self.platform.clinics.is_open_at(cid, "07:00", "08:00"))


class ValidationUtilityTests(unittest.TestCase):
    def test_validate_email_lowercases(self):
        self.assertEqual(validate_email("A@Example.COM"), "a@example.com")

    def test_validate_time_range(self):
        with self.assertRaises(ValidationError):
            validate_time("24:00")

    def test_overlaps_half_open(self):
        self.assertTrue(overlaps("10:00", "10:30", "10:15", "10:45"))
        self.assertFalse(overlaps("10:00", "10:30", "10:30", "11:00"))

    def test_paginate(self):
        page = paginate(list(range(25)), page=2, per_page=10)
        self.assertEqual(page["items"], list(range(10, 20)))
        self.assertEqual(page["pages"], 3)
        self.assertEqual(page["total"], 25)

    def test_format_money(self):
        self.assertEqual(format_money(15050), "USD 150.50")
        self.assertEqual(format_money(-500), "-USD 5.00")


if __name__ == "__main__":
    unittest.main()
