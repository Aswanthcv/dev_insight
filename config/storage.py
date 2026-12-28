"""Private filesystem storage for repository content.

Files are written under ``settings.PRIVATE_ROOT`` and never exposed through a
public base URL; downloads go through authenticated views only.
"""
from __future__ import annotations

from django.conf import settings
from django.core.files.storage import FileSystemStorage


class PrivateStorage(FileSystemStorage):
    """Filesystem storage rooted at the private data directory."""

    def __init__(self, **kwargs):
        kwargs.setdefault("location", str(settings.PRIVATE_ROOT))
        kwargs.setdefault("base_url", None)
        super().__init__(**kwargs)


private_storage = PrivateStorage()
