"""Fetcher for alpha_vantage. Owner: Carl.

Rules: read keys/User-Agent from pipeline.config (never hard-code); cache every raw response under data/cache/
(git-ignored) and never re-fetch what is cached; return raw JSON. snapshot.py trims to as_of and normalizes.
See data/README.md for endpoints and limits.
"""
from __future__ import annotations


def fetch(*args, **kwargs):
    raise NotImplementedError("TODO (Carl)")
