"""Shared data types for every agent."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Finding:
    severity: str  # info | warn | critical
    message: str
    evidence: dict = field(default_factory=dict)


@dataclass
class RecommendedAction:
    """A proposed change. It is a draft until a human approves it."""

    action: str  # e.g. pause_campaign, shift_budget, exclude_placement
    target: str
    reason: str
    payload: dict = field(default_factory=dict)
    requires_approval: bool = True  # spend / claims / publishing always do


@dataclass
class AgentResult:
    agent: str
    summary: str
    findings: list[Finding] = field(default_factory=list)
    actions: list[RecommendedAction] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def worst_severity(self) -> str:
        order = {"info": 0, "warn": 1, "critical": 2}
        if not self.findings:
            return "info"
        return max((f.severity for f in self.findings), key=lambda s: order[s])
