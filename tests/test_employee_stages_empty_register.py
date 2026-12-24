"""Employee fan-out stages tolerate a completed-but-empty pay register."""

import pytest

import ukg_extract_pipeline_dashboard as m


@pytest.fixture(autouse=True)
def fresh_cache(monkeypatch):
    monkeypatch.setattr(m, "_CACHE", {})


def test_empty_register_after_pay_register_ran_yields_nothing():
    """The register ran but the window held no pay dates: the employee
    fan-out stages must produce empty outputs, not crash the run."""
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


def test_demographic_and_education_stages_are_registered():
    """The two new per-employee stages exist in the stage table and registry."""
    names = [name for name, _fmt in m.STAGES]
    assert "employee_demographic_details" in names
    assert "employee_education" in names
    assert "employee_demographic_details" in m.STAGE_FUNCS
    assert "employee_education" in m.STAGE_FUNCS


def test_demographic_and_education_endpoints_use_employeeid(monkeypatch):
    """Both new stages hit their endpoints with the employeeId parameter."""
    calls = []

    def fake(path, id_param):
        calls.append((path, id_param))
        return iter(())

    monkeypatch.setattr(m, "_per_employee", fake)
    list(m.employee_demographic_details())
    list(m.employee_education())
    assert ("personnel/v1/employee-demographic-details", "employeeId") in calls
    assert ("personnel/v1/employee-education", "employeeId") in calls


def test_employment_details_also_uses_employeeid(monkeypatch):
    """employeeId works on every per-employee endpoint: no employeeID exception."""
    calls = []

    def fake(path, id_param):
        calls.append((path, id_param))
        return iter(())

    monkeypatch.setattr(m, "_per_employee", fake)
    list(m.employee_employment_details())
    assert calls == [("personnel/v1/employee-employment-details", "employeeId")]
