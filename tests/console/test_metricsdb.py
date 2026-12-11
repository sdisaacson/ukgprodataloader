"""resolve_metrics_db: tenant slug -> metrics db path, with safe fallback."""

import pytest

from console.metricsdb import DEFAULT_DB, resolve_metrics_db


def test_valid_slug_resolves_to_tenant_db():
    assert (
        resolve_metrics_db("testtenant")
        == "console/tenants/testtenant/pipeline_metrics.sqlite"
    )
    assert (
        resolve_metrics_db("retail-department")
        == "console/tenants/retail-department/pipeline_metrics.sqlite"
    )


def test_missing_or_invalid_slug_falls_back_to_default_db():
    for bad in (None, "", "../etc", "a/b", "..", ".", "Tenant UPPER", "space slug"):
        assert resolve_metrics_db(bad) == DEFAULT_DB


@pytest.mark.parametrize("slug, expected", [
    ("retail-department", True),
    ("a", True),
    ("", False),
    ("Nope!!", False),
    ("-x", False),
    ("x-", False),
    (None, False),
    (123, False),
])
def test_is_valid_slug_mirrors_resolver(slug, expected):
    from console.metricsdb import is_valid_slug, resolve_metrics_db

    resolves_to_tenant = resolve_metrics_db(slug) != DEFAULT_DB
    assert is_valid_slug(slug) is expected
    assert is_valid_slug(slug) is resolves_to_tenant  # the two never disagree
