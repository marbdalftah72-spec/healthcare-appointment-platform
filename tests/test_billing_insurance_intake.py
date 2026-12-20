import unittest

from support import book_default, make_platform
from healthcare_platform.errors import StateError, ValidationError


class BillingTests(unittest.TestCase):
    def setUp(self):
        self.ctx = make_platform()
        self.platform = self.ctx["platform"]
        self.appointment = book_default(self.ctx)

    def make_invoice(self):
        return self.platform.billing.create_invoice(
            self.appointment["id"], self.ctx["omar"]["id"],
            [{"label": "Consultation", "amount_cents": 15000}])

    def test_create_invoice_totals(self):
        invoice = self.make_invoice()
        self.assertEqual(invoice["total_cents"], 15000)
        self.assertEqual(invoice["balance_cents"], 15000)
        self.assertEqual(invoice["status"], "unpaid")

    def test_partial_then_full_payment(self):
        invoice = self.make_invoice()
        partial = self.platform.billing.pay(invoice["id"], 5000)
        self.assertEqual(partial["status"], "partial")
        self.assertEqual(partial["balance_cents"], 10000)
        paid = self.platform.billing.pay(invoice["id"], 10000)
        self.assertEqual(paid["status"], "paid")
        self.assertEqual(paid["balance_cents"], 0)

    def test_overpayment_rejected(self):
        invoice = self.make_invoice()
        with self.assertRaises(ValidationError):
            self.platform.billing.pay(invoice["id"], 15001)

    def test_add_charge(self):
        invoice = self.make_invoice()
        updated = self.platform.billing.add_charge(invoice["id"], "Lab test", 4000)
        self.assertEqual(updated["total_cents"], 19000)

    def test_refund(self):
        invoice = self.make_invoice()
        self.platform.billing.pay(invoice["id"], 15000)
        refunded = self.platform.billing.refund(invoice["id"])
        self.assertEqual(refunded["status"], "refunded")
        self.assertEqual(refunded["paid_cents"], 0)

    def test_void_unpaid(self):
        invoice = self.make_invoice()
        self.assertEqual(self.platform.billing.void(invoice["id"])["status"], "void")

    def test_void_paid_rejected(self):
        invoice = self.make_invoice()
        self.platform.billing.pay(invoice["id"], 15000)
        with self.assertRaises(StateError):
            self.platform.billing.void(invoice["id"])

    def test_outstanding_balance(self):
        invoice = self.make_invoice()
        self.platform.billing.pay(invoice["id"], 5000)
        self.assertEqual(self.platform.billing.outstanding_cents(
            self.ctx["omar"]["id"]), 10000)

    def test_complete_visit_creates_invoice(self):
        result = self.platform.complete_visit(
            self.appointment["id"],
            extra_charges=[{"label": "ECG", "amount_cents": 3000}])
        self.assertEqual(result["appointment"]["status"], "completed")
        self.assertEqual(result["invoice"]["total_cents"], 18000)


class InsuranceTests(unittest.TestCase):
    def setUp(self):
        self.platform = make_platform()["platform"]

    def test_no_insurance_patient_pays_all(self):
        estimate = self.platform.insurance.estimate("none", 10000)
        self.assertEqual(estimate["patient_pays_cents"], 10000)
        self.assertEqual(estimate["insurer_pays_cents"], 0)

    def test_premium_plan(self):
        estimate = self.platform.insurance.estimate("premium", 10000)
        # copay 500, then 95% of remaining 9500 = 9025 insurer
        self.assertEqual(estimate["insurer_pays_cents"], 9025)
        self.assertEqual(estimate["patient_pays_cents"], 975)

    def test_deductible_applies(self):
        estimate = self.platform.insurance.estimate("standard", 100000)
        self.assertEqual(estimate["deductible_applied_cents"], 25000)
        self.assertGreater(estimate["insurer_pays_cents"], 0)

    def test_deductible_already_met(self):
        estimate = self.platform.insurance.estimate(
            "standard", 100000, deductible_met_cents=25000)
        self.assertEqual(estimate["deductible_applied_cents"], 0)

    def test_split_sums_to_charge(self):
        estimate = self.platform.insurance.estimate("basic", 43210)
        self.assertEqual(
            estimate["insurer_pays_cents"] + estimate["patient_pays_cents"], 43210)

    def test_register_custom_plan(self):
        self.platform.insurance.register_plan("gold", 90, 1000, 100)
        self.assertIn("gold", self.platform.insurance.plan_names())


class IntakeTests(unittest.TestCase):
    def setUp(self):
        self.platform = make_platform()["platform"]

    def test_emergency_symptom(self):
        result = self.platform.intake.assess(["chest_pain"])
        self.assertEqual(result["urgency"], "emergency")
        self.assertTrue(result["emergency"])

    def test_low_urgency_checkup(self):
        result = self.platform.intake.assess(["checkup"])
        self.assertEqual(result["urgency"], "low")
        self.assertEqual(result["suggested_duration_minutes"], 30)

    def test_medium_urgency(self):
        result = self.platform.intake.assess(["high_fever"], pain_level=0)
        self.assertIn(result["urgency"], ("medium", "high"))

    def test_pain_and_age_raise_score(self):
        base = self.platform.intake.assess(["cough"])
        raised = self.platform.intake.assess(["cough"], age=70, pain_level=8)
        self.assertGreater(raised["score"], base["score"])

    def test_unknown_symptom_rejected(self):
        with self.assertRaises(ValidationError):
            self.platform.intake.assess(["teleportation"])

    def test_invalid_pain_level(self):
        with self.assertRaises(ValidationError):
            self.platform.intake.assess(["cough"], pain_level=11)


if __name__ == "__main__":
    unittest.main()
