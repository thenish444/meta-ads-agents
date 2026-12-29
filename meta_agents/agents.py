"""The 10 core agents (+ CLM / SEO / social hooks).

Every agent is a pure function: data in, AgentResult out. Agents never
call the Meta API and never mutate anything. They find, explain and
recommend; a human approves. That separation is the product.

Data schema (see data/sample.json):
  campaigns[]: name, spend, impressions, clicks, leads, contacted,
    counselling_done, qualified, paid, revenue, frequency, ctr,
    prev_ctr, cpm, prev_cpm, daily_budget, spent_today, target_cac,
    disapproved (bool), placements[] {name, spend, leads}
  creatives[]: name, hook_score (0-10), message_score, offer_score,
    cta_score, spend, ctr, prev_ctr, frequency, thumb_stop_rate
  landing_pages[]: url, status_code, load_ms, pixel_ok, capi_ok,
    feed_errors
  competitors[]: name, angle, offer
  social_trends[]: topic, momentum (0-1)
"""

from __future__ import annotations

from .models import AgentResult, Finding, RecommendedAction


def _safe_div(a: float, b: float) -> float:
    return a / b if b else 0.0


def _cac(c: dict) -> float:
    return _safe_div(c.get("spend", 0), c.get("paid", 0))


# 1 ------------------------------------------------------------------
def anomaly_guardrail(data: dict) -> AgentResult:
    """Hourly spend / CPL / CAC / disapproval watchdog."""
    findings, actions = [], []
    for c in data.get("campaigns", []):
        if c.get("disapproved"):
            findings.append(Finding("critical", f"{c['name']}: ad disapproved", {}))
            actions.append(RecommendedAction(
                "draft_appeal", c["name"],
                "Disapproved ad needs a human-reviewed appeal; never auto-submit claims."))
        pacing = _safe_div(c.get("spent_today", 0), c.get("daily_budget", 0))
        if pacing > 1.2:
            findings.append(Finding("critical",
                f"{c['name']}: spent {pacing:.0%} of daily budget already",
                {"spent_today": c.get("spent_today"), "daily_budget": c.get("daily_budget")}))
            actions.append(RecommendedAction(
                "pause_campaign", c["name"], "Overspend guardrail tripped.",
                {"pacing": round(pacing, 2)}))
        if c.get("prev_cpm") and c.get("cpm", 0) > 1.5 * c["prev_cpm"]:
            findings.append(Finding("warn",
                f"{c['name']}: CPM up {c['cpm'] / c['prev_cpm']:.1f}x vs previous period",
                {"cpm": c["cpm"], "prev_cpm": c["prev_cpm"]}))
        cac, target = _cac(c), c.get("target_cac", 0)
        if target and cac > 1.5 * target:
            findings.append(Finding("critical",
                f"{c['name']}: CAC {cac:,.0f} is >1.5x target {target:,.0f}",
                {"cac": round(cac), "target_cac": target}))
    return AgentResult("anomaly_guardrail",
                       f"{len(findings)} anomaly finding(s)", findings, actions)


# 2 ------------------------------------------------------------------
def creative_analysis(data: dict) -> AgentResult:
    """Score creatives before they go live, against past-winner criteria."""
    findings, actions = [], []
    for cr in data.get("creatives", []):
        score = sum(cr.get(k, 0) for k in
                    ("hook_score", "message_score", "offer_score", "cta_score")) / 4
        if score < 6:
            findings.append(Finding("warn",
                f"{cr['name']}: pre-launch score {score:.1f}/10 — fix before spending",
                {"score": round(score, 1)}))
            actions.append(RecommendedAction(
                "revise_creative", cr["name"],
                "Weak hook/message/offer/CTA. Draft fixes for human review; do not launch."))
        elif score >= 8:
            findings.append(Finding("info",
                f"{cr['name']}: pre-launch score {score:.1f}/10 — cleared for test budget",
                {"score": round(score, 1)}))
    return AgentResult("creative_analysis",
                       f"Scored {len(data.get('creatives', []))} creative(s)", findings, actions)


# 3 ------------------------------------------------------------------
def creative_fatigue(data: dict) -> AgentResult:
    """Frequency + CTR decay + CPM rise = a winner dying."""
    findings, actions = [], []
    for cr in data.get("creatives", []):
        decay = _safe_div(cr.get("ctr", 0), cr.get("prev_ctr", 0)) if cr.get("prev_ctr") else 1
        if cr.get("frequency", 0) > 3 and decay < 0.7:
            findings.append(Finding("warn",
                f"{cr['name']}: fatigue — frequency {cr['frequency']}, CTR at {decay:.0%} of peak",
                {"frequency": cr["frequency"], "ctr_ratio": round(decay, 2)}))
            actions.append(RecommendedAction(
                "refresh_creative", cr["name"],
                "Brief a refresh of the winning angle before CAC breaks."))
    return AgentResult("creative_fatigue",
                       f"{len(findings)} fatigued creative(s)", findings, actions)


# 4 ------------------------------------------------------------------
def account_audit(data: dict) -> AgentResult:
    """Six-check audit ending in ONE change list, not a 40-page report."""
    checks = []
    campaigns = data.get("campaigns", [])
    checks.append(("Structure", len(campaigns) > 0,
                   f"{len(campaigns)} campaign(s) present"))
    checks.append(("Tracking", all(p.get("pixel_ok") and p.get("capi_ok")
                                   for p in data.get("landing_pages", [])),
                   "Pixel + CAPI on every landing page"))
    checks.append(("Frequency", all(c.get("frequency", 0) <= 4 for c in campaigns),
                   "No campaign above frequency 4"))
    checks.append(("CAC discipline", all(
        not c.get("target_cac") or _cac(c) <= 1.5 * c["target_cac"] for c in campaigns),
        "CAC within 1.5x target everywhere"))
    checks.append(("Creative supply", len(data.get("creatives", [])) >= 3,
                   "At least 3 live/test creatives"))
    checks.append(("Feed health", all(p.get("feed_errors", 0) == 0
                                      for p in data.get("landing_pages", [])),
                   "Zero catalogue feed errors"))
    findings = [Finding("info" if ok else "warn", f"{name}: {'pass' if ok else 'FAIL'} — {note}")
                for name, ok, note in checks]
    score = sum(1 for _, ok, _ in checks if ok)
    actions = [RecommendedAction("fix_audit_item", name, note)
               for name, ok, note in checks if not ok]
    return AgentResult("account_audit", f"Audit score {score}/6", findings, actions)


# 5 ------------------------------------------------------------------
def placement_audience_pruning(data: dict) -> AgentResult:
    """Find placements/audiences eating budget with no downstream value."""
    findings, actions = [], []
    for c in data.get("campaigns", []):
        for p in c.get("placements", []):
            if p.get("spend", 0) >= 1000 and p.get("leads", 0) == 0:
                findings.append(Finding("warn",
                    f"{c['name']} / {p['name']}: spent {p['spend']:,.0f}, zero leads",
                    {"spend": p["spend"]}))
                actions.append(RecommendedAction(
                    "exclude_placement", f"{c['name']} / {p['name']}",
                    "Draft exclusion for approval; check downstream quality first.",
                    {"spend": p["spend"]}))
    return AgentResult("placement_audience_pruning",
                       f"{len(findings)} wasteful placement(s)", findings, actions)


# 6 ------------------------------------------------------------------
def lead_quality_funnel(data: dict) -> AgentResult:
    """CPL lies. Cost per counselling done and per enrolment tell the truth."""
    findings, actions = [], []
    for c in data.get("campaigns", []):
        leads, contacted = c.get("leads", 0), c.get("contacted", 0)
        counselled, paid = c.get("counselling_done", 0), c.get("paid", 0)
        if not leads:
            continue
        cpl = _safe_div(c["spend"], leads)
        cpc = _safe_div(c["spend"], counselled)
        cac = _cac(c)
        findings.append(Finding("info",
            f"{c['name']}: CPL {cpl:,.0f} | cost/counselling {cpc:,.0f} | CAC {cac:,.0f} "
            f"| contact {contacted / leads:.0%} | counselling { _safe_div(counselled, contacted):.0%} of contacted",
            {"cpl": round(cpl), "cost_per_counselling": round(cpc), "cac": round(cac)}))
        if contacted and counselled / contacted < 0.5:
            findings.append(Finding("warn",
                f"{c['name']}: only {counselled / contacted:.0%} of contacted leads complete "
                "counselling — fix with CLM (speed-to-lead, WhatsApp/email nurture) "
                "before shifting budget", {}))
            actions.append(RecommendedAction(
                "launch_clm_journey", c["name"],
                "Draft nurture journey for no-shows; human approves copy and sends."))
    return AgentResult("lead_quality_funnel",
                       "Funnel economics by campaign (CPL vs counselling vs CAC)",
                       findings, actions)


# 7 ------------------------------------------------------------------
def budget_pacing(data: dict) -> AgentResult:
    """Pacing vs target; recommend gradual shifts, never move money alone."""
    findings, actions = [], []
    ranked = sorted((c for c in data.get("campaigns", []) if c.get("paid")),
                    key=_cac)
    for c in data.get("campaigns", []):
        pacing = _safe_div(c.get("spent_today", 0), c.get("daily_budget", 0))
        findings.append(Finding("info",
            f"{c['name']}: pacing {pacing:.0%} of daily budget, CAC {_cac(c):,.0f}",
            {"pacing": round(pacing, 2)}))
    if len(ranked) >= 2:
        best, worst = ranked[0], ranked[-1]
        if _cac(worst) > 1.5 * _cac(best):
            actions.append(RecommendedAction(
                "shift_budget", f"{worst['name']} -> {best['name']}",
                f"CAC {_cac(worst):,.0f} vs {_cac(best):,.0f}. Recommend a gradual "
                "10-20% shift after CLM fixes; human approves the amount.",
                {"from_cac": round(_cac(worst)), "to_cac": round(_cac(best))}))
    return AgentResult("budget_pacing", "Pacing + reallocation recommendations",
                       findings, actions)


# 8 ------------------------------------------------------------------
def monday_reporting(data: dict) -> AgentResult:
    """The Monday read: what changed, why, what we did, what is next."""
    campaigns = data.get("campaigns", [])
    spend = sum(c.get("spend", 0) for c in campaigns)
    paid = sum(c.get("paid", 0) for c in campaigns)
    revenue = sum(c.get("revenue", 0) for c in campaigns)
    lines = [
        f"Spend {spend:,.0f} | Paid {paid} | Blended CAC {_safe_div(spend, paid):,.0f} "
        f"| Revenue {revenue:,.0f} | ROAS {_safe_div(revenue, spend):.2f}",
    ]
    for c in campaigns:
        lines.append(f"- {c['name']}: spend {c.get('spend', 0):,.0f}, "
                     f"leads {c.get('leads', 0)}, paid {c.get('paid', 0)}, CAC {_cac(c):,.0f}")
    findings = [Finding("info", line) for line in lines]
    return AgentResult("monday_reporting", "Weekly read (numbers first, no vanity metrics)",
                       findings, [])


# 9 ------------------------------------------------------------------
def landing_feed_qa(data: dict) -> AgentResult:
    """Silent killers: broken pages, slow loads, dead tracking, feed errors."""
    findings, actions = [], []
    for p in data.get("landing_pages", []):
        problems = []
        if p.get("status_code", 200) != 200:
            problems.append(f"HTTP {p['status_code']}")
        if p.get("load_ms", 0) > 3000:
            problems.append(f"slow load {p['load_ms']}ms")
        if not p.get("pixel_ok"):
            problems.append("Pixel missing/broken")
        if not p.get("capi_ok"):
            problems.append("CAPI missing/broken")
        if p.get("feed_errors", 0):
            problems.append(f"{p['feed_errors']} feed error(s)")
        if problems:
            findings.append(Finding("critical",
                f"{p['url']}: " + ", ".join(problems), {"problems": problems}))
            actions.append(RecommendedAction(
                "fix_tracking_or_page", p["url"],
                "Fix before scaling spend into a broken funnel."))
    return AgentResult("landing_feed_qa",
                       f"{len(findings)} page/feed problem(s)", findings, actions)


# 10 -----------------------------------------------------------------
def competitor_trend_watcher(data: dict) -> AgentResult:
    """Competitor angles + trend hooks -> creative briefs, not copycats."""
    findings, actions = [], []
    for comp in data.get("competitors", []):
        findings.append(Finding("info",
            f"{comp['name']}: angle '{comp.get('angle', '')}', offer '{comp.get('offer', '')}'"))
    for trend in data.get("social_trends", []):
        if trend.get("momentum", 0) >= 0.7:
            findings.append(Finding("info",
                f"Trend '{trend['topic']}' momentum {trend['momentum']:.0%} — worth a brief"))
            actions.append(RecommendedAction(
                "draft_creative_brief", trend["topic"],
                "Social handler drafts ideas; design team produces; human approves "
                "claims and final copy before scheduling."))
    return AgentResult("competitor_trend_watcher",
                       "Competitor + trend brief inputs", findings, actions)


# Hooks: CLM / SEO / social ------------------------------------------
def clm_seo_social_hooks(data: dict) -> AgentResult:
    """Extension points: lifecycle, SEO/AEO and social scheduling drafts."""
    findings = [
        Finding("info", "CLM hook: no-show / drop-off journeys drafted from funnel agent output; sends need approval."),
        Finding("info", "SEO/AEO hook: weekly AI-visibility + search-demand check feeding landing-page briefs."),
        Finding("info", "Social hook: trend -> ideas -> design -> human approval -> schedule. Never auto-post."),
    ]
    return AgentResult("clm_seo_social_hooks", "Lifecycle / SEO / social extension points",
                       findings, [])


ALL_AGENTS = [
    anomaly_guardrail, creative_analysis, creative_fatigue, account_audit,
    placement_audience_pruning, lead_quality_funnel, budget_pacing,
    monday_reporting, landing_feed_qa, competitor_trend_watcher,
    clm_seo_social_hooks,
]


def run_all(data: dict) -> list[AgentResult]:
    return [agent(data) for agent in ALL_AGENTS]
