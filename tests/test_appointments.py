import unittest

from support import MONDAY, SATURDAY, TUESDAY, book_default, make_platform
from healthcare_platform.errors import ConflictError, StateError, ValidationError


class BookingTests(unittest.TestCase):
    def setUp(self):
        self.ctx = make_platform()
        self.platform = self.ctx["platform"]

    def test_book_success(self):
        appointment = book_default(self.ctx)
        self.assertEqual(appointment["status"], "scheduled")
        self.assertEqual(appointment["end"], "10:30")

    def test_book_sends_notification(self):
        book_default(self.ctx)
        notes = self.platform.notifications.list_for(self.ctx["omar"]["id"])
        self.assertEqual(len(notes), 1)
        self.assertIn("confirmed", notes[0]["subject"].lower())

    def test_provider_conflict(self):
        book_default(self.ctx)
        with self.assertRaises(ConflictError):
            book_default(self.ctx, patient="mona", start="10:15")

    def test_patient_conflict_across_providers(self):
        book_default(self.ctx)
        with self.assertRaises(ConflictError):
            book_default(self.ctx, provider="karim", start="10:15")

    def test_back_to_back_allowed(self):
        book_default(self.ctx)
        second = book_default(self.ctx, patient="mona", start="10:30")
        self.assertEqual(second["start"], "10:30")

    def test_book_weekend_unavailable(self):
        with self.assertRaises(ConflictError):
            book_default(self.ctx, date_str=SATURDAY)

    def test_book_outside_hours(self):
        with self.assertRaises(ConflictError):
            book_default(self.ctx, start="18:00")

    def test_book_in_past_rejected(self):
        with self.assertRaises(ValidationError):
            book_default(self.ctx, date_str="2029-12-31")

    def test_book_invalid_duration(self):
        with self.assertRaises(ValidationError):
            book_default(self.ctx, duration=17)

    def test_book_inactive_patient(self):
        self.platform.patients.deactivate(self.ctx["omar"]["id"])
        with self.assertRaises(StateError):
            book_default(self.ctx)

    def test_cancel_frees_slot(self):
        appointment = book_default(self.ctx)
        self.platform.appointments.cancel(appointment["id"])
        rebooked = book_default(self.ctx, patient="mona")
        self.assertEqual(rebooked["status"], "scheduled")

    def test_reschedule(self):
        appointment = book_default(self.ctx)
        moved = self.platform.appointments.reschedule(
            appointment["id"], TUESDAY, "11:00")
        self.assertEqual((moved["date"], moved["start"], moved["end"]),
                         (TUESDAY, "11:00", "11:30"))

    def test_reschedule_into_conflict(self):
        book_default(self.ctx)
        other = book_default(self.ctx, patient="mona", start="11:00")
        with self.assertRaises(ConflictError):
            self.platform.appointments.reschedule(other["id"], MONDAY, "10:00")

    def test_lifecycle_happy_path(self):
        appointment = book_default(self.ctx)
        self.platform.appointments.check_in(appointment["id"])
        done = self.platform.appointments.complete(appointment["id"], notes="ok")
        self.assertEqual(done["status"], "completed")
        self.assertEqual(done["notes"], "ok")

    def test_invalid_transition(self):
        appointment = book_default(self.ctx)
        with self.assertRaises(StateError):
            self.platform.appointments.complete(appointment["id"])

    def test_no_show(self):
        appointment = book_default(self.ctx)
        record = self.platform.appointments.mark_no_show(appointment["id"])
        self.assertEqual(record["status"], "no_show")

    def test_list_filters(self):
        book_default(self.ctx)
        book_default(self.ctx, patient="mona", provider="karim", start="12:00")
        self.assertEqual(len(self.platform.appointments.list(
            patient_id=self.ctx["omar"]["id"])), 1)
        self.assertEqual(len(self.platform.appointments.list(date_str=MONDAY)), 2)
        self.assertEqual(len(self.platform.appointments.list(status="cancelled")), 0)

    def test_upcoming_for_patient(self):
        book_default(self.ctx)
        rows = self.platform.appointments.upcoming_for_patient(
            self.ctx["omar"]["id"], from_date="2030-01-01")
        self.assertEqual(len(rows), 1)


class SchedulingTests(unittest.TestCase):
    def setUp(self):
        self.ctx = make_platform()
        self.platform = self.ctx["platform"]

    def test_slots_for_day_count(self):
        slots = self.platform.scheduling.slots_for_day(
            self.ctx["layla"]["id"], MONDAY, 30)
        self.assertEqual(len(slots), 16)  # 09:00-17:00 in 30-minute slots
        self.assertEqual(slots[0]["start"], "09:00")

    def test_slots_exclude_booked(self):
        book_default(self.ctx)
        slots = self.platform.scheduling.slots_for_day(
            self.ctx["layla"]["id"], MONDAY, 30)
        starts = [s["start"] for s in slots]
        self.assertNotIn("10:00", starts)
        self.assertEqual(len(slots), 15)

    def test_slots_weekend_empty(self):
        slots = self.platform.scheduling.slots_for_day(
            self.ctx["layla"]["id"], SATURDAY, 30)
        self.assertEqual(slots, [])

    def test_find_next_available_skips_weekend(self):
        slot = self.platform.scheduling.find_next_available(
            self.ctx["layla"]["id"], SATURDAY, 30)
        self.assertEqual(slot["date"], "2030-01-14")  # following Monday

    def test_find_across_providers(self):
        results = self.platform.scheduling.find_across_providers(
            "cardiology", MONDAY, 30)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["provider_name"], "Dr. Layla Hassan")

    def test_is_free(self):
        book_default(self.ctx)
        self.assertFalse(self.platform.scheduling.is_free(
            self.ctx["layla"]["id"], MONDAY, "10:00", "10:30"))
        self.assertTrue(self.platform.scheduling.is_free(
            self.ctx["layla"]["id"], MONDAY, "11:00", "11:30"))


class WaitlistTests(unittest.TestCase):
    def setUp(self):
        self.ctx = make_platform()
        self.platform = self.ctx["platform"]

    def test_join_and_queue_priority(self):
        self.platform.waitlist.join(self.ctx["omar"]["id"],
                                    self.ctx["layla"]["id"], MONDAY)
        self.platform.waitlist.join(self.ctx["mona"]["id"],
                                    self.ctx["layla"]["id"], MONDAY, priority=5)
        queue = self.platform.waitlist.queue(self.ctx["layla"]["id"], MONDAY)
        self.assertEqual(queue[0]["patient_id"], self.ctx["mona"]["id"])

    def test_duplicate_waitlist_rejected(self):
        self.platform.waitlist.join(self.ctx["omar"]["id"],
                                    self.ctx["layla"]["id"], MONDAY)
        with self.assertRaises(ConflictError):
            self.platform.waitlist.join(self.ctx["omar"]["id"],
                                        self.ctx["layla"]["id"], MONDAY)

    def test_cancel_and_promote(self):
        appointment = book_default(self.ctx)
        self.platform.waitlist.join(self.ctx["mona"]["id"],
                                    self.ctx["layla"]["id"], MONDAY)
        result = self.platform.cancel_and_promote(appointment["id"])
        self.assertEqual(result["promoted"]["status"], "promoted")
        notes = self.platform.notifications.list_for(self.ctx["mona"]["id"])
        self.assertTrue(any("slot" in n["subject"].lower() for n in notes))

    def test_leave_waitlist(self):
        entry = self.platform.waitlist.join(self.ctx["omar"]["id"],
                                            self.ctx["layla"]["id"], MONDAY)
        self.platform.waitlist.leave(entry["id"])
        self.assertEqual(self.platform.waitlist.queue(
            self.ctx["layla"]["id"], MONDAY), [])


if __name__ == "__main__":
    unittest.main()
