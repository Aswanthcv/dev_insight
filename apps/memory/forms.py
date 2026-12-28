"""Forms for organizational memory entries."""
from __future__ import annotations

from django import forms

from .models import MemoryEntry


class MemoryEntryForm(forms.ModelForm):
    class Meta:
        model = MemoryEntry
        fields = ("title", "decision", "rationale", "alternatives", "tags")
        widgets = {
            "title": forms.TextInput(
                attrs={"placeholder": "e.g. Use PostgreSQL full-text search"}
            ),
            "decision": forms.Textarea(
                attrs={"rows": 4, "placeholder": "What was decided"}
            ),
            "rationale": forms.Textarea(
                attrs={"rows": 3, "placeholder": "Why this decision was made"}
            ),
            "alternatives": forms.Textarea(
                attrs={"rows": 2, "placeholder": "Alternatives considered (optional)"}
            ),
            "tags": forms.TextInput(
                attrs={"placeholder": "storage, search, performance"}
            ),
        }

    def clean_title(self) -> str:
        title = (self.cleaned_data.get("title") or "").strip()
        if len(title) < 3:
            raise forms.ValidationError("Title must be at least 3 characters.")
        return title[:200]

    def clean_decision(self) -> str:
        decision = (self.cleaned_data.get("decision") or "").strip()
        if len(decision) < 5:
            raise forms.ValidationError("Describe the decision in a few words.")
        return decision

    def clean_tags(self) -> str:
        tags = self.cleaned_data.get("tags") or ""
        parts = [t.strip() for t in tags.split(",") if t.strip()]
        return ", ".join(dict.fromkeys(parts))[:300]
