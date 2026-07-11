from __future__ import annotations

import hashlib


def content_hash(content: str | bytes) -> str:
    if isinstance(content, str):
        content = content.encode("utf-8", errors="ignore")
    return hashlib.sha256(content).hexdigest()
