"""Insurance coverage estimation: copay, deductible, coinsurance split."""
from .validation import validate_money_cents, validate_percent

PLANS = {
    "basic": {"coverage_percent": 50.0, "deductible_cents": 50000, "copay_cents": 2500},
    "standard": {"coverage_percent": 80.0, "deductible_cents": 25000, "copay_cents": 1500},
    "premium": {"coverage_percent": 95.0, "deductible_cents": 0, "copay_cents": 500},
    "none": {"coverage_percent": 0.0, "deductible_cents": 0, "copay_cents": 0},
}


class InsuranceService:
    def __init__(self, plans=None):
        self.plans = dict(PLANS)
        if plans:
            self.plans.update(plans)

    def register_plan(self, name, coverage_percent, deductible_cents, copay_cents):
        self.plans[name.lower()] = {
            "coverage_percent": validate_percent(coverage_percent, "coverage_percent"),
            "deductible_cents": validate_money_cents(deductible_cents, "deductible_cents", allow_zero=True),
            "copay_cents": validate_money_cents(copay_cents, "copay_cents", allow_zero=True),
        }
        return self.plans[name.lower()]

    def plan(self, name):
        return self.plans.get((name or "none").lower(), self.plans["none"])

    def estimate(self, plan_name, charge_cents, deductible_met_cents=0):
        validate_money_cents(charge_cents, "charge_cents", allow_zero=True)
        plan = self.plan(plan_name)
        copay = min(plan["copay_cents"], charge_cents)
        remaining = charge_cents - copay
        deductible_due = max(0, plan["deductible_cents"] - deductible_met_cents)
        deductible_applied = min(deductible_due, remaining)
        remaining -= deductible_applied
        insurer_pays = int(round(remaining * plan["coverage_percent"] / 100.0))
        patient_pays = charge_cents - insurer_pays
        return {
            "plan": (plan_name or "none").lower(),
            "charge_cents": charge_cents,
            "copay_cents": copay,
            "deductible_applied_cents": deductible_applied,
            "insurer_pays_cents": insurer_pays,
            "patient_pays_cents": patient_pays,
        }

    def plan_names(self):
        return sorted(self.plans)
