"""Approval queue: the human gate between recommendation and execution.

Agents only ever *enqueue* RecommendedActions. A human lists, approves or
rejects them. Execution (in meta_api.py) refuses anything that is not
approved here, and refuses everything while dry-run is on.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .models import RecommendedAction


class ApprovalQueue:
    def __init__(self, path: str | Path = "approval_queue.json"):
        self.path = Path(path)
        self.items: list[dict] = []
        if self.path.exists():
            self.items = json.loads(self.path.read_text() or "[]")

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.items, indent=2))

    def enqueue(self, agent: str, action: RecommendedAction) -> dict:
        item = {
            "id": uuid.uuid4().hex[:12],
            "agent": agent,
            "action": action.action,
            "target": action.target,
            "reason": action.reason,
            "payload": action.payload,
            "status": "pending",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "decided_at": None,
            "decided_by": None,
        }
        self.items.append(item)
        self._save()
        return item

    def enqueue_result(self, result) -> list[dict]:
        return [self.enqueue(result.agent, a) for a in result.actions if a.requires_approval]

    def list(self, status: str | None = None) -> list[dict]:
        return [i for i in self.items if status is None or i["status"] == status]

    def get(self, item_id: str) -> dict:
        for item in self.items:
            if item["id"] == item_id:
                return item
        raise KeyError(f"No approval item {item_id!r}")

    def decide(self, item_id: str, approved: bool, decided_by: str = "human") -> dict:
        item = self.get(item_id)
        if item["status"] != "pending":
            raise ValueError(f"Item {item_id} already {item['status']}")
        item["status"] = "approved" if approved else "rejected"
        item["decided_at"] = datetime.now(timezone.utc).isoformat()
        item["decided_by"] = decided_by
        self._save()
        return item

    def is_approved(self, item_id: str) -> bool:
        try:
            return self.get(item_id)["status"] == "approved"
        except KeyError:
            return False
