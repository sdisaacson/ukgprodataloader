"""Resolve which metrics sqlite file a dashboard request should read."""

import re

DEFAULT_DB = "pipeline_metrics.sqlite"

# Tenant slugs are lowercase words joined by single dashes (registry.create_tenant).
_SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def is_valid_slug(slug: object) -> bool:
    """True when a slug resolves to a tenant DB path, not the default DB."""
    return isinstance(slug, str) and bool(_SLUG_RE.match(slug))


def resolve_metrics_db(slug: object) -> str:
    """Metrics DB for a tenant slug, or the default working-dir DB.

    Existence is deliberately not checked here: the dashboard decides how to
    present a missing file; this only answers "which file is meant".
    """
    if is_valid_slug(slug):
        return f"console/tenants/{slug}/pipeline_metrics.sqlite"
    return DEFAULT_DB
