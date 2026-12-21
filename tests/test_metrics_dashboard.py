"""metrics_dashboard.py is a marimo notebook. The import smoke-test catches
edit-time syntax breaks; the cell-level tests below execute real cells with a
stub `mo` so the dashboard's unit/link behavior is a regression the suite
catches, not something verified only by hand."""

import types

import pandas as pd

import metrics_dashboard


class _StubMd:
    def __init__(self, text=""):
        self.text = text


class _StubUi:
    def run_button(self, label):
        return _StubMd(label)


class _StubMo:
    def __init__(self, params):
        self._params = params
        self.ui = _StubUi()
        self.stats: list[dict] = []

    def query_params(self):
        return self._params

    def md(self, text=""):
        return _StubMd(text)

    def hstack(self, items, **kwargs):
        return _StubMd(" | ".join(getattr(i, "text", str(i)) for i in items))

    def vstack(self, items, **kwargs):
        return self.hstack(items, **kwargs)

    def stat(self, value="", label="", caption=None, bordered=False):
        self.stats.append({"value": value, "label": label})
        return _StubMd(f"{label}: {value}")

    def callout(self, text, kind="info"):
        return _StubMd(str(text))

    def stop(self, *args, **kwargs):
        # test cells run outside marimo's runtime; halting is not under test
        return None


_STUB_SQLITE3 = types.SimpleNamespace(connect=lambda *a, **k: object())


def _run_cell(snippet: str, **kwargs):
    """Run one notebook cell by a source substring; returns its defs namespace."""
    cell = next(
        c
        for c in metrics_dashboard.app._cell_manager.cells()
        if snippet in c._cell.code
    )
    _, ns = cell.run(**kwargs)
    return ns


def test_notebook_imports_and_defines_app():
    assert metrics_dashboard.app is not None


def test_header_cell_links_render_in_tenant_mode():
    ns = _run_cell(
        "tenant_nav",
        mo=_StubMo({"tenant": "retail-department"}),
        sqlite3=_STUB_SQLITE3,
    )
    nav = ns["tenant_nav"].text
    # Raw <a> markup with target="_top": the links render inside the
    # console's metrics iframe, and a plain navigation would boot a second
    # copy of the SPA inside the iframe (the double-nav-bar bug).
    assert '<a href="/tenants/retail-department/files" target="_top">📁 Extract Files</a>' in nav
    assert '<a href="/tenants/retail-department" target="_top">⚙️ Tenant settings</a>' in nav


def test_header_cell_standalone_renders_no_links():
    ns = _run_cell("tenant_nav", mo=_StubMo({}), sqlite3=_STUB_SQLITE3)
    assert ns["tenant_nav"].text == ""


def test_header_cell_invalid_slug_renders_no_links():
    ns = _run_cell(
        "tenant_nav",
        mo=_StubMo({"tenant": "Nope!!"}),
        sqlite3=_STUB_SQLITE3,
    )
    assert ns["tenant_nav"].text == ""


def _metrics_df(*, file_size_bytes):
    """Minimal job_metrics frame: one extract row plus one load_job row."""
    return pd.DataFrame(
        {
            "load_id": ["L1", "L2"],
            "step": ["extract", "load_job:company_pay_statements"],
            "total_rows": [5, None],
            "file_size_bytes": [None, file_size_bytes],
            "has_exception": [0, 0],
        }
    )


def test_stats_cell_auto_scales_loaded_volume():
    mo = _StubMo({})
    _run_cell("Total Loaded Volume", df=_metrics_df(file_size_bytes=3435973836), mo=mo)
    assert {"label": "Total Loaded Volume", "value": "3.2 GB"} in mo.stats


def test_stats_cell_zero_volume_reads_0_B():
    mo = _StubMo({})
    _run_cell("Total Loaded Volume", df=_metrics_df(file_size_bytes=None), mo=mo)
    assert {"label": "Total Loaded Volume", "value": "0 B"} in mo.stats


def test_header_cell_shows_export_rows_when_counted(monkeypatch):
    from console import extractfiles

    monkeypatch.setattr(
        extractfiles,
        "read_row_counts",
        lambda tables_dir: {"total_rows": 405097, "files": {}, "tables": {}},
    )
    ns = _run_cell(
        "tenant_nav", mo=_StubMo({"tenant": "retail-department"}), sqlite3=_STUB_SQLITE3
    )
    assert "405,097 rows in current export" in ns["tenant_nav"].text
    assert 'target="_top"' in ns["tenant_nav"].text  # nav links unaffected


def test_header_cell_hides_export_line_without_manifest():
    ns = _run_cell(
        "tenant_nav", mo=_StubMo({"tenant": "retail-department"}), sqlite3=_STUB_SQLITE3
    )
    assert "rows in current export" not in ns["tenant_nav"].text
    assert 'target="_top"' in ns["tenant_nav"].text
