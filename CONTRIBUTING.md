# Contributing

Thanks for helping make one-person performance marketing safer and stronger.

## Ground rules

1. **Approval gate is sacred.** No agent may mutate an ad account, spend
   money, make a claim, or publish anything without a human-approved item
   in the approval queue. PRs that weaken this will not be merged.
2. **Dry-run by default.** New integrations must simulate before they act.
3. **Stdlib only** for the core package, so anyone can run it with zero
   install friction. Optional integrations go behind extras.
4. **Synthetic data only** in examples and tests. Never commit real account
   data, tokens, or client information.
5. Agents are pure functions: data in, `AgentResult` out. Keep them testable.

## Workflow

```bash
python -m unittest discover -s tests -v
python -m meta_agents demo
```

Add a test for every new agent or rule, update the catalogue table in the
README, and keep findings explainable: a marketer should understand *why*
the agent flagged something from the message alone.
