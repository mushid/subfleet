"""report layer: unified collection and rendering of command output (human text / --json)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field


@dataclass
class Item:
    tag: str          # e.g. OK / DIRTY / NOT-IN-MANIFEST
    subject: str      # repo name or card id
    message: str = ""
    data: dict = field(default_factory=dict)


# which tags count as a "finding" (→ exit 1) is decided by each command's own fail_tags set.
@dataclass
class Report:
    title: str
    items: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    def add(self, tag: str, subject: str, message: str = "", **data) -> None:
        self.items.append(Item(tag, subject, message, data))

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    def count(self, *tags: str) -> int:
        return sum(1 for i in self.items if i.tag in tags)

    def exit_code(self, fail_tags: set) -> int:
        return 1 if any(i.tag in fail_tags for i in self.items) else 0

    def render_text(self, fail_tags: set) -> str:
        lines = [f"=== {self.title} ==="]
        width = max((len(i.tag) for i in self.items), default=0)
        for i in self.items:
            mark = "!" if i.tag in fail_tags else " "
            msg = f"  {i.message}" if i.message else ""
            lines.append(f" {mark}[{i.tag.ljust(width)}] {i.subject}{msg}")
        for w in self.warnings:
            lines.append(f"  ~ warning: {w}")
        n_fail = sum(1 for i in self.items if i.tag in fail_tags)
        lines.append(f"--- {len(self.items)} items, {n_fail} findings, "
                     f"{len(self.warnings)} warnings ---")
        return "\n".join(lines)

    def render_json(self, fail_tags: set) -> str:
        return json.dumps({
            "title": self.title,
            "items": [{"tag": i.tag, "subject": i.subject,
                       "message": i.message, **({"data": i.data} if i.data else {})}
                      for i in self.items],
            "warnings": self.warnings,
            "findings": sum(1 for i in self.items if i.tag in fail_tags),
        }, ensure_ascii=False, indent=2)


def emit(report: Report, fail_tags: set, as_json: bool) -> int:
    print(report.render_json(fail_tags) if as_json else report.render_text(fail_tags))
    return report.exit_code(fail_tags)
