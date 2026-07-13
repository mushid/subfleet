"""knowledge card parsing: frontmatter (restricted YAML) + body + ⚓ anchor syntax.

Anchor: ⚓`<workspace-relative path>[:<symbol literal>]`
Cards = .md files under kb/arch/** and kb/domain/** (decisions/ are ADRs with their
own naming rule; INDEX.md / glossary.md / map/ / TEMPLATE.md are not cards).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from ..manifest import ManifestError, parse_restricted_yaml

ANCHOR_RE = re.compile(r"⚓`([^`\n]+)`")
BODY_LIMIT = 150
VALID_STATUS = ("draft", "active", "superseded")
REQUIRED_FIELDS = ("id", "title", "read_when", "status", "anchors_verified")
CARD_DIRS = ("arch", "domain")
ADR_NAME_RE = re.compile(r"^\d{4}-[a-z0-9][a-z0-9-]*\.md$")


class CardError(Exception):
    pass


@dataclass
class Anchor:
    raw: str
    path: str
    symbol: str = ""


@dataclass
class Card:
    file: Path              # absolute path
    rel: str                # relative to kb root, e.g. arch/app/sdm.md
    meta: dict = field(default_factory=dict)
    body_lines: int = 0
    anchors: list = field(default_factory=list)     # list[Anchor]
    bad_anchor_count: int = 0                        # count of ⚓ not followed by `…`

    @property
    def id(self) -> str:
        return str(self.meta.get("id", ""))

    @property
    def status(self) -> str:
        return str(self.meta.get("status", ""))

    def missing_fields(self) -> list:
        return [f for f in REQUIRED_FIELDS if not str(self.meta.get(f, "")).strip()]


def parse_card(kb_dir: Path, file: Path) -> Card:
    text = file.read_text(encoding="utf-8")
    lines = text.splitlines()
    card = Card(file=file, rel=file.relative_to(kb_dir).as_posix())
    if not lines or lines[0].strip() != "---":
        raise CardError(f"{card.rel}: missing frontmatter (first line must be ---)")
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        raise CardError(f"{card.rel}: unterminated frontmatter") from None
    try:
        card.meta = parse_restricted_yaml("\n".join(lines[1:end]))
    except ManifestError as e:
        raise CardError(f"{card.rel}: frontmatter parse failed: {e}") from e

    body = "\n".join(lines[end + 1:])
    card.body_lines = len([l for l in lines[end + 1:]])
    for m in ANCHOR_RE.finditer(body):
        raw = m.group(1).strip()
        path, _, symbol = raw.partition(":")
        card.anchors.append(Anchor(raw=raw, path=path.strip(),
                                   symbol=symbol.strip()))
    card.bad_anchor_count = body.count("⚓") - len(card.anchors)
    return card


def find_card_files(kb_dir: Path) -> list:
    out = []
    for sub in CARD_DIRS:
        d = kb_dir / sub
        if d.is_dir():
            out.extend(sorted(d.rglob("*.md")))
    return [f for f in out if f.name not in ("README.md", "TEMPLATE.md")]


def find_adr_files(kb_dir: Path) -> list:
    d = kb_dir / "decisions"
    if not d.is_dir():
        return []
    return [f for f in sorted(d.glob("*.md")) if f.name != "README.md"]
