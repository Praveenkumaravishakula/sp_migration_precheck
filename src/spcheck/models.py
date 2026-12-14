from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Severity(str, Enum):
    ERROR = "error"      # will fail or be blocked in SharePoint Online
    WARNING = "warning"  # allowed, but risky or worth a look


@dataclass(frozen=True)
class Item:
    """One file or folder from a source inventory."""
    path: str            # forward-slash path relative to the library root
    size_bytes: int = 0
    is_folder: bool = False

    @property
    def parts(self) -> tuple[str, ...]:
        return tuple(p for p in self.path.replace("\\", "/").split("/") if p)

    @property
    def name(self) -> str:
        return self.parts[-1] if self.parts else ""


@dataclass(frozen=True)
class Issue:
    rule: str
    severity: Severity
    path: str
    message: str
