# Meta Ads Agents

**10 agents to run Meta Ads without a big team.**

For solo performance marketers and small teams handling serious budgets. The agents check spend, creatives, placements, lead quality and landing pages, then recommend what to change. You approve before anything goes live.

**Try it in 2 minutes, no account or keys needed:** run the demo on sample data below and read the findings.

By [Mohd Danish](https://ansaridanish.com), Head of Performance Marketing. Free and open source, MIT licence.

## What the demo shows

```text
$ python -m meta_agents demo
Flagged: budget pacing 130%, a disapproved ad, CPM 1.8x,
a fatigued winner (frequency 4.2), Audience Network spend
with zero leads, counselling completion only 30%.
11 recommendations queued for your approval. No ad account touched.
```


**Become a full-stack performance marketer. You approve before anything goes live.**

10 agents that do the research, monitoring, drafting and recommending a
large-budget Meta account needs, built for a one-person marketing team.
Agents never spend, claim or publish on their own: every consequential
action lands in an approval queue for a human to approve or reject.

By [Mohd Danish](https://www.ansaridanish.com) — performance marketing
leader, 10+ years across Meta, Google and app UA. Companion repo:
`google-ads-agents` (same architecture, Google side).

## Quickstart (no install, no credentials)

Python 3.10+, standard library only.

```bash
git clone https://github.com/thenish444/meta-ads-agents.git
cd meta-ads-agents

python -m meta_agents agents   # list the catalogue
python -m meta_agents demo     # run all agents on synthetic sample data
python -m meta_agents approvals list
python -m meta_agents approvals approve <id>
python -m unittest discover -s tests -v
```

The demo enqueues recommendations into `approval_queue.json` and touches
no ad account. That is the whole point.

## The agents

| # | Agent | What it does | Output |
|---|-------|--------------|--------|
| 1 | `anomaly_guardrail` | Hourly spend pacing, CPM spikes, CAC vs target, disapprovals | Alerts + draft pause/appeal |
| 2 | `creative_analysis` | Scores hook/message/offer/CTA before launch vs past winners | Launch / revise verdict |
| 3 | `creative_fatigue` | Frequency + CTR decay on winning creatives | Refresh brief trigger |
| 4 | `account_audit` | Six-check audit (structure, tracking, frequency, CAC, creative supply, feed) | Score /6 + one change list |
| 5 | `placement_audience_pruning` | Placements/audiences spending with zero downstream value | Draft exclusions |
| 6 | `lead_quality_funnel` | Contacted → counselling → qualified → paid; cost per counselling & enrolment, not just CPL | Funnel economics + CLM fix |
| 7 | `budget_pacing` | Pacing vs daily budget, CAC-ranked reallocation | Gradual shift recommendation |
| 8 | `monday_reporting` | Weekly read: spend, paid, blended CAC, ROAS, by campaign | Numbers-first report |
| 9 | `landing_feed_qa` | HTTP status, load time, Pixel, CAPI, catalogue feed errors | Fix-before-scaling list |
| 10 | `competitor_trend_watcher` | Competitor angles/offers + trend momentum | Creative brief inputs |
| + | `clm_seo_social_hooks` | CLM journeys, SEO/AEO visibility, social draft → design → approve → schedule | Extension points |

Run one agent: `python -m meta_agents run lead_quality_funnel`

## Architecture

```mermaid
flowchart LR
    D[Account + CRM data<br/>sample.json / your export / Meta API reads] --> A[10 agents<br/>pure functions]
    A --> F[Findings<br/>explainable, evidence attached]
    A --> R[Recommended actions<br/>drafts only]
    R --> Q[(Approval queue<br/>approval_queue.json)]
    Q -->|human approves| E[Executor<br/>meta_api.py]
    Q -->|human rejects| X[Discarded, logged]
    E -->|dry-run by default| S[Simulated change]
    E -->|live: dry_run off + confirm + approved| M[Meta Marketing API]
```

## Safety rules (non-negotiable)

1. **Human approval before anything goes live** — spend changes, claims,
   publishing, sends. No exceptions, no "trusted agent" mode.
2. **Dry-run by default.** Live mutation needs three things at once:
   `dry_run=False`, `confirm=True`, and an approved queue item.
   Missing any one raises `PermissionError` (covered by tests).
3. **Agents are pure functions.** They cannot call the API. Only the
   executor can, and only with an approved item.
4. **No secrets in the repo.** Tokens live in environment variables
   (see `.env.example`). Sample data is synthetic.
5. **Explainable findings.** Every flag carries its evidence numbers, so
   the approver can judge in seconds.

## Using your own data

Export or assemble a JSON file in the schema documented at the top of
`meta_agents/agents.py` (campaigns, creatives, landing pages,
competitors, trends), then:

```bash
python -m meta_agents demo --data my_account.json
```

For live reads, set `META_ACCESS_TOKEN` and `META_AD_ACCOUNT_ID` and use
`MetaAdsClient(dry_run=False).get_campaigns()`. Wire your CRM stages
(contacted / counselling / qualified / paid) into the campaign records to
unlock the funnel agent — that is where cheap leads get exposed as
expensive ones.

## Project layout

```
meta_agents/
  agents.py     the 10 agents + hooks (pure functions)
  approval.py   approval queue (the human gate)
  meta_api.py   Meta Marketing API layer, dry-run, triple-gated mutations
  models.py     Finding / RecommendedAction / AgentResult
  cli.py        agents | demo | run | approvals
data/sample.json  synthetic demo data
tests/            unittest suite (agents, gate, CLI)
```

## Roadmap

- Scheduled runs (hourly guardrail, daily pacing, Monday read) with
  Slack/WhatsApp approval buttons
- Offline conversion upload helper (CRM stages → Meta) behind the same gate
- Creative brief generator fed by fatigue + trend agents
- Google Ads companion repo with identical approval architecture

## License

MIT — see [LICENSE](LICENSE). Independent project, not affiliated with Meta.
