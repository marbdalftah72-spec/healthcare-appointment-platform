"""Billing: invoices, charges, payments, refunds. Money is integer cents."""
from .errors import NotFoundError, StateError, ValidationError
from .models import Invoice
from .utils import new_id, now_iso
from .validation import require_nonempty, validate_money_cents


class BillingService:
    def __init__(self, store, audit):
        self.store = store
        self.audit = audit

    def _save(self, invoice):
        data = invoice.to_dict()
        # Persist without derived fields; they are recomputed on read.
        stored = {k: v for k, v in data.items()
                  if k not in ("total_cents", "balance_cents")}
        self.store.put("invoices", stored)
        return data

    def create_invoice(self, appointment_id, patient_id, items=None, actor="system"):
        if not self.store.get("appointments", appointment_id):
            raise NotFoundError(f"appointment not found: {appointment_id}")
        if not self.store.get("patients", patient_id):
            raise NotFoundError(f"patient not found: {patient_id}")
        invoice = Invoice(id=new_id("inv"), appointment_id=appointment_id,
                          patient_id=patient_id, items=[], created_at=now_iso())
        for item in items or []:
            invoice.items.append(self._clean_item(item))
        record = self._save(invoice)
        self.audit.record(actor, "invoice.create", "invoice", invoice.id)
        return record

    def _clean_item(self, item):
        return {
            "label": require_nonempty(item.get("label"), "label"),
            "amount_cents": validate_money_cents(item.get("amount_cents"), allow_zero=True),
        }

    def get(self, invoice_id):
        record = self.store.get("invoices", invoice_id)
        if not record:
            raise NotFoundError(f"invoice not found: {invoice_id}")
        return Invoice.from_dict(record).to_dict()

    def _load(self, invoice_id):
        record = self.store.get("invoices", invoice_id)
        if not record:
            raise NotFoundError(f"invoice not found: {invoice_id}")
        return Invoice.from_dict(record)

    def add_charge(self, invoice_id, label, amount_cents, actor="system"):
        invoice = self._load(invoice_id)
        if invoice.status in ("paid", "void", "refunded"):
            raise StateError(f"cannot charge a {invoice.status} invoice")
        invoice.items.append(self._clean_item(
            {"label": label, "amount_cents": amount_cents}))
        invoice.status = "partial" if invoice.paid_cents else "unpaid"
        record = self._save(invoice)
        self.audit.record(actor, "invoice.charge", "invoice", invoice_id, label)
        return record

    def pay(self, invoice_id, amount_cents, actor="system"):
        validate_money_cents(amount_cents)
        invoice = self._load(invoice_id)
        if invoice.status in ("paid", "void", "refunded"):
            raise StateError(f"cannot pay a {invoice.status} invoice")
        if amount_cents > invoice.balance_cents:
            raise ValidationError("payment exceeds outstanding balance")
        invoice.paid_cents += amount_cents
        invoice.status = "paid" if invoice.balance_cents == 0 else "partial"
        record = self._save(invoice)
        self.audit.record(actor, "invoice.pay", "invoice", invoice_id,
                          str(amount_cents))
        return record

    def refund(self, invoice_id, actor="system"):
        invoice = self._load(invoice_id)
        if invoice.paid_cents == 0:
            raise StateError("nothing to refund")
        invoice.paid_cents = 0
        invoice.status = "refunded"
        record = self._save(invoice)
        self.audit.record(actor, "invoice.refund", "invoice", invoice_id)
        return record

    def void(self, invoice_id, actor="system"):
        invoice = self._load(invoice_id)
        if invoice.paid_cents:
            raise StateError("refund before voiding a paid invoice")
        invoice.status = "void"
        record = self._save(invoice)
        self.audit.record(actor, "invoice.void", "invoice", invoice_id)
        return record

    def list_for_patient(self, patient_id):
        return [Invoice.from_dict(r).to_dict() for r in self.store.all("invoices")
                if r["patient_id"] == patient_id]

    def outstanding_cents(self, patient_id=None):
        rows = self.store.all("invoices")
        if patient_id:
            rows = [r for r in rows if r["patient_id"] == patient_id]
        return sum(Invoice.from_dict(r).balance_cents for r in rows
                   if r["status"] in ("unpaid", "partial"))
