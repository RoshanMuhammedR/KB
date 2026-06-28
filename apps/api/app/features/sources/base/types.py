from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class RawDocument:
    identifier: str
    content: str
    title: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SourceMetadata:
    title: str
    source_type: str
    identifier: str
    metadata: dict[str, Any] = field(default_factory=dict)

