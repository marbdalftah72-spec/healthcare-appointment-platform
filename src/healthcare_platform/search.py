"""Cross-entity search with ranking and pagination."""
from .utils import paginate


class SearchService:
    def __init__(self, store):
        self.store = store

    def _match(self, record, fields, needle):
        return any(needle in str(record.get(field, "")).lower() for field in fields)

    def search_all(self, query, page=1, per_page=20):
        needle = (query or "").strip().lower()
        if not needle:
            return paginate([], page, per_page)
        results = []
        specs = [
            ("patient", "patients", ("name", "email")),
            ("provider", "providers", ("name", "specialty", "email")),
            ("clinic", "clinics", ("name", "city", "address")),
            ("appointment", "appointments", ("reason", "status", "date")),
        ]
        for kind, collection, fields in specs:
            for record in self.store.all(collection):
                if self._match(record, fields, needle):
                    label = record.get("name") or record.get("reason") or record["id"]
                    results.append({"kind": kind, "id": record["id"], "label": label})
        results.sort(key=lambda r: (r["kind"], r["label"].lower()))
        return paginate(results, page, per_page)

    def providers_by_specialty_and_city(self, specialty, city):
        clinics = {c["id"] for c in self.store.all("clinics")
                   if c["city"].lower() == city.lower() and c["active"]}
        return [p for p in self.store.all("providers")
                if p["specialty"] == specialty.lower() and p["active"]
                and p["clinic_id"] in clinics]
