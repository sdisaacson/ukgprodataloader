# tests/console/test_registry.py
import json, pytest
from console.registry import (Tenant, create_tenant, get_tenant,
                              list_tenants, set_contact_email, slugify, tenant_dir)

def test_create_writes_layout(tmp_path):
    slug = create_tenant(tmp_path, "Retail Department")
    assert slug == "retail-department"
    d = tenant_dir(tmp_path, slug)
    assert (d / ".dlt").is_dir()
    assert json.loads((d / "tenant.json").read_text()) == {
        "display_name": "Retail Department"}
    assert get_tenant(tmp_path, slug) == Tenant(slug, "Retail Department")

def test_slugify_rejects_empty_or_punctuation():
    with pytest.raises(ValueError): slugify("")
    with pytest.raises(ValueError): slugify("!!!")

def test_duplicate_rejected(tmp_path):
    create_tenant(tmp_path, "Alpha")
    with pytest.raises(ValueError): create_tenant(tmp_path, "Alpha")

def test_list_sorted_and_skips_strays(tmp_path):
    create_tenant(tmp_path, "Beta Co")
    create_tenant(tmp_path, "Alpha")
    (tmp_path / "not-a-tenant.txt").write_text("x")
    assert [t.slug for t in list_tenants(tmp_path)] == ["alpha", "beta-co"]


def test_contact_email_round_trip(tmp_path):
    slug = create_tenant(tmp_path, "Retail Department")
    d = tenant_dir(tmp_path, slug)
    assert get_tenant(tmp_path, slug).contact_email == ""
    set_contact_email(d, "billing@customer.example")
    assert get_tenant(tmp_path, slug).contact_email == "billing@customer.example"
    set_contact_email(d, "")
    assert get_tenant(tmp_path, slug).contact_email == ""
