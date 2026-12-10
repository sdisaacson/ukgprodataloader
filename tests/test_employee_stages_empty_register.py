"""Employee fan-out stages tolerate a completed-but-empty pay register."""

import pytest

import ukg_extract_pipeline_dashboard as m


@pytest.fixture(autouse=True)
def fresh_cache(monkeypatch):
    monkeypatch.setattr(m, "_CACHE", {})


def test_empty_register_after_pay_register_ran_yields_nothing():
    """The register ran but the window held no pay dates: stages 5-9 must
    produce empty outputs, not crash the run."""
    m._CACHE["pay_register_ran"] = True
    m._CACHE["employee_ids"] = set()

    assert list(m._per_employee("personnel/v1/employee-employment-details", "employeeID")) == []


def test_missing_pay_register_still_raises():
    """True misuse — employee stages without pay_register ever running — keeps
    the guard."""
    with pytest.raises(RuntimeError, match="run stage pay_register first"):
        list(m._per_employee("personnel/v1/employee-employment-details", "employeeID"))


def test_pay_register_sets_the_ran_sentinel(monkeypatch):
    """Even a zero-row register marks itself as run, so the empty case and the
    misuse case stay distinguishable."""
    monkeypatch.setattr(
        m, "_per_pay_date", lambda path: iter(())
    )
    list(m.pay_register())
    assert m._CACHE.get("pay_register_ran") is True
