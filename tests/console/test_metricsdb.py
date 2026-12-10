"""resolve_metrics_db: tenant slug -> metrics db path, with safe fallback."""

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
