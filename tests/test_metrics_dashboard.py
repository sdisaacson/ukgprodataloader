"""metrics_dashboard.py is a marimo notebook: cell bodies only run in the
marimo runtime, so the import smoke-test is what catches edit-time breaks."""


def test_notebook_imports_and_defines_app():
    import metrics_dashboard

    assert metrics_dashboard.app is not None
