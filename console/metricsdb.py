"""Resolve which metrics sqlite file a dashboard request should read."""

import re

DEFAULT_DB = "pipeline_metrics.sqlite"

# Tenant slugs are lowercase words joined by single dashes (registry.create_tenant).
_SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def resolve_metrics_db(slug: object) -> str:
    """Metrics DB for a tenant slug, or the default working-dir DB.

    Existence is deliberately not checked here: the dashboard decides how to
    present a missing file; this only answers "which file is meant".
    """
    if isinstance(slug, str) and _SLUG_RE.match(slug):
        return f"console/tenants/{slug}/pipeline_metrics.sqlite"
    return DEFAULT_DB
