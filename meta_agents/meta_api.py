"""Meta Marketing API layer — safe by construction.

Defaults:
- dry_run=True: reads return sample/stub data, mutations are simulated.
- A mutation additionally requires: dry_run=False, an explicit
  confirm=True flag, AND an approved item in the ApprovalQueue.
  Missing any one of those raises PermissionError. There is no path
  where an agent spends money or publishes anything on its own.

Live reads use the Graph API via urllib (stdlib only). Set
META_ACCESS_TOKEN and META_AD_ACCOUNT_ID in your environment; never
commit them. See .env.example.
"""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request

GRAPH = "https://graph.facebook.com/v21.0"


class MetaAdsClient:
    def __init__(self, access_token: str | None = None, ad_account_id: str | None = None,
                 dry_run: bool = True):
        self.access_token = access_token or os.environ.get("META_ACCESS_TOKEN", "")
        self.ad_account_id = ad_account_id or os.environ.get("META_AD_ACCOUNT_ID", "")
        self.dry_run = dry_run

    # -- reads ---------------------------------------------------------
    def get_campaigns(self) -> list[dict]:
        if self.dry_run:
            return [{"id": "dry-run", "name": "Dry-run campaign (no live call made)"}]
        self._require_credentials()
        url = (f"{GRAPH}/act_{self.ad_account_id}/campaigns?"
               + urllib.parse.urlencode({
                   "fields": "name,status,daily_budget",
                   "access_token": self.access_token,
               }))
        with urllib.request.urlopen(url, timeout=30) as resp:  # noqa: S310
            return json.loads(resp.read()).get("data", [])

    # -- mutations (triple-gated) --------------------------------------
    def mutate(self, action: str, target_id: str, params: dict,
               approval_queue, approval_id: str, confirm: bool = False) -> dict:
        if self.dry_run:
            return {"dry_run": True, "action": action, "target": target_id,
                    "params": params, "note": "Simulated. Nothing was changed."}
        if not confirm:
            raise PermissionError("Mutation refused: pass confirm=True explicitly.")
        if not approval_queue.is_approved(approval_id):
            raise PermissionError(
                f"Mutation refused: approval item {approval_id!r} is not approved.")
        self._require_credentials()
        body = urllib.parse.urlencode({**params, "access_token": self.access_token}).encode()
        req = urllib.request.Request(f"{GRAPH}/{target_id}", data=body, method="POST")
        with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310
            return {"dry_run": False, "action": action, "target": target_id,
                    "response": json.loads(resp.read())}

    def _require_credentials(self) -> None:
        if not self.access_token or not self.ad_account_id:
            raise RuntimeError(
                "Set META_ACCESS_TOKEN and META_AD_ACCOUNT_ID (see .env.example), "
                "or keep dry_run=True.")
