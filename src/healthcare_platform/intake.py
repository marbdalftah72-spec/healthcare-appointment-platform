"""Symptom intake scoring that suggests urgency and visit length.

This is a scheduling aid only. It never diagnoses; emergencies are
always routed to urgent care guidance.
"""
from .errors import ValidationError

SYMPTOM_WEIGHTS = {
    "chest_pain": 50, "breathing_difficulty": 50, "severe_bleeding": 50,
    "loss_of_consciousness": 50, "stroke_signs": 50,
    "high_fever": 25, "severe_pain": 25, "vomiting": 15,
    "dizziness": 15, "rash": 10, "cough": 8, "headache": 8,
    "back_pain": 8, "fatigue": 5, "mild_fever": 10, "sore_throat": 5,
    "follow_up": 0, "checkup": 0, "vaccination": 0,
}

EMERGENCY_SYMPTOMS = {"chest_pain", "breathing_difficulty", "severe_bleeding",
                      "loss_of_consciousness", "stroke_signs"}


class IntakeService:
    def assess(self, symptoms, age=0, pain_level=0):
        if not isinstance(symptoms, (list, tuple)):
            raise ValidationError("symptoms must be a list")
        unknown = [s for s in symptoms if s not in SYMPTOM_WEIGHTS]
        if unknown:
            raise ValidationError(f"unknown symptoms: {unknown}")
        if not isinstance(pain_level, int) or not 0 <= pain_level <= 10:
            raise ValidationError("pain_level must be 0..10")
        score = sum(SYMPTOM_WEIGHTS[s] for s in symptoms)
        score += pain_level * 2
        if age >= 65 or (0 < age <= 5):
            score += 10
        emergency = bool(EMERGENCY_SYMPTOMS.intersection(symptoms))
        if emergency or score >= 60:
            urgency, timeframe, minutes = "emergency", "immediately", 60
        elif score >= 35:
            urgency, timeframe, minutes = "high", "within 24 hours", 45
        elif score >= 15:
            urgency, timeframe, minutes = "medium", "within 3 days", 30
        else:
            urgency, timeframe, minutes = "low", "within 2 weeks", 30
        return {
            "score": score,
            "urgency": urgency,
            "recommended_timeframe": timeframe,
            "suggested_duration_minutes": minutes,
            "emergency": emergency,
            "guidance": ("Seek emergency care now." if emergency
                         else "Book an appointment in the recommended timeframe."),
        }

    def known_symptoms(self):
        return sorted(SYMPTOM_WEIGHTS)
