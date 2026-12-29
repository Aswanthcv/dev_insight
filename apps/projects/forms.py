"""Forms for project creation and settings."""
from __future__ import annotations

import json

from django import forms

from .models import Project


class MultipleFileInput(forms.ClearableFileInput):
    """File input that allows selecting every file in a browser folder."""

    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    """FileField that validates and returns a list of uploaded files.

    Django's ``FileField`` cleans a single value, so a folder picker with the
    ``multiple`` attribute would otherwise keep only the last selected file.
    """

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        if not data:
            return []
        single_file_clean = super().clean
        items = data if isinstance(data, (list, tuple)) else [data]
        return [single_file_clean(item, initial) for item in items]


class ProjectCreateForm(forms.Form):
    """Create a project from a ZIP, a folder upload or a GitHub URL."""

    name = forms.CharField(
        max_length=120,
        required=True,
        label="Project name",
        widget=forms.TextInput(
            attrs={"placeholder": "e.g. billing-service", "autocomplete": "off"}
        ),
    )
    description = forms.CharField(
        required=False,
        label="Description",
        widget=forms.Textarea(attrs={"rows": 2, "placeholder": "Optional context for your team"}),
    )
    source_type = forms.ChoiceField(
        choices=Project.SourceType.choices,
        initial=Project.SourceType.ZIP,
        label="Source",
        widget=forms.RadioSelect,
    )
    archive = forms.FileField(
        required=False,
        label="ZIP archive",
        help_text=f"Maximum {50} MB compressed.",
    )
    directory_files = MultipleFileField(
        required=False,
        allow_empty_file=True,
        label="Folder files",
        widget=MultipleFileInput(
            attrs={
                "webkitdirectory": "",
                "directory": "",
                "multiple": "",
            }
        ),
        help_text="Select a project folder in your browser (files are re-archived server side).",
    )
    directory_paths = forms.CharField(
        required=False,
        widget=forms.HiddenInput,
        label="Folder relative paths",
    )
    github_url = forms.URLField(
        required=False,
        max_length=500,
        label="GitHub repository URL",
        help_text="Public HTTPS repository, e.g. https://github.com/owner/repo",
        widget=forms.URLInput(attrs={"placeholder": "https://github.com/owner/repo"}),
    )

    def clean_name(self) -> str:
        name = (self.cleaned_data.get("name") or "").strip()
        if len(name) < 2:
            raise forms.ValidationError("Project name must be at least 2 characters.")
        return name

    def clean(self):
        cleaned = super().clean()
        source_type = cleaned.get("source_type")
        archive = cleaned.get("archive")
        directory_files = cleaned.get("directory_files")
        github_url = (cleaned.get("github_url") or "").strip()

        if source_type == Project.SourceType.ZIP and not archive:
            self.add_error("archive", "Choose a ZIP archive to upload.")
        if source_type == Project.SourceType.DIRECTORY:
            if not directory_files:
                self.add_error(
                    "directory_files", "Choose a folder containing your project files."
                )
            else:
                raw_paths = (cleaned.get("directory_paths") or "").strip()
                if raw_paths:
                    try:
                        paths = json.loads(raw_paths)
                    except (TypeError, ValueError):
                        paths = None
                    if (
                        not isinstance(paths, list)
                        or len(paths) != len(directory_files)
                        or not all(isinstance(p, str) and p.strip() for p in paths)
                    ):
                        self.add_error(
                            "directory_files",
                            "Folder upload metadata did not match the selected files. "
                            "Choose the folder again.",
                        )
                    else:
                        cleaned["directory_paths"] = paths
        if source_type == Project.SourceType.GITHUB:
            if not github_url:
                self.add_error("github_url", "Enter a public GitHub repository URL.")
            else:
                from .services.ingest_source import validate_github_url

                try:
                    cleaned["github_url"] = validate_github_url(github_url)
                except ValueError as exc:
                    self.add_error("github_url", str(exc))
        if archive is not None and not archive.name.lower().endswith(".zip"):
            self.add_error("archive", "Only .zip archives are accepted.")
        return cleaned


class ProjectSettingsForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ("name", "description")
        widgets = {
            "name": forms.TextInput(attrs={"autocomplete": "off"}),
            "description": forms.Textarea(attrs={"rows": 3}),
        }

    def clean_name(self) -> str:
        name = (self.cleaned_data.get("name") or "").strip()
        if len(name) < 2:
            raise forms.ValidationError("Project name must be at least 2 characters.")
        return name
