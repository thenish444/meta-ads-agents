"""Meta Ads Agents — automate Meta Ads work with human approvals.

Agents research, monitor, draft and recommend. A human approves spend,
claims and anything that goes live. Nothing mutates an ad account by
default: the Meta API layer is dry-run unless explicitly enabled, and
even then every mutation needs an approved item in the approval queue.
"""

__version__ = "0.1.0"
