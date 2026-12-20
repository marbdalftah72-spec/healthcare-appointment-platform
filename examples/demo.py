"""End-to-end demo: seed, book, waitlist, complete, bill, report.

Run from the project root:
    PYTHONPATH=src python3 examples/demo.py
"""
import json

from healthcare_platform import Api, HealthcarePlatform


def main():
    platform = HealthcarePlatform()
    ids = platform.seed_demo()
    print("Seeded:", json.dumps(ids, indent=2))

    # A new patient joins the waitlist for a fully booked morning.
    nour = platform.patients.register("Nour Ali", "nour@example.com", age=41)
    platform.waitlist.join(nour["id"], ids["providers"][1], "2030-01-07",
                           reason="urgent follow-up", priority=3)

    # Cancelling the first appointment promotes the waitlist head.
    result = platform.cancel_and_promote(ids["appointments"][1])
    print("Cancelled:", result["appointment"]["id"],
          "| promoted:", result["promoted"])

    # Complete a visit, invoice it, estimate insurance, and pay the rest.
    visit = platform.complete_visit(
        ids["appointments"][0],
        extra_charges=[{"label": "ECG", "amount_cents": 3000}])
    invoice = visit["invoice"]
    estimate = platform.insurance.estimate("standard", invoice["total_cents"])
    print("Invoice total (cents):", invoice["total_cents"])
    print("Insurance estimate:", json.dumps(estimate, indent=2))
    platform.billing.pay(invoice["id"], estimate["patient_pays_cents"])
    print("Invoice after patient payment:",
          platform.billing.get(invoice["id"])["status"])

    # Intake scoring and the API-like dispatcher.
    print("Intake:", platform.intake.assess(["high_fever", "cough"], pain_level=4))
    api = Api(platform)
    print("API /health:", api.handle("GET", "/health"))
    print("Summary:", json.dumps(platform.reporting.summary(), indent=2))


if __name__ == "__main__":
    main()
