"""Tests for Product and Category database models and constraints."""

from decimal import Decimal

import pytest
from accounts.models import User, UserRole
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from organizations.models import Organization
from products.barcodes import generate_ean13_barcode, validate_ean13
from products.models import Category, Product
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_product_and_category_constraints() -> None:
    org_a = Organization.objects.create(name="Catalog Org A")
    org_b = Organization.objects.create(name="Catalog Org B")

    parent = Category.objects.create(organization=org_a, name="Electronics", code="ELEC")
    child = Category.objects.create(
        organization=org_a,
        name="Sensors",
        code="SENS",
        parent=parent,
    )
    assert child.parent_id == parent.id

    p1 = Product.objects.create(
        organization=org_a,
        category=child,
        sku="SKU-1001",
        barcode="8901234567890",
        name="IoT Temperature Sensor",
        unit_cost=Decimal("18.50"),
        selling_price=Decimal("32.00"),
    )
    assert p1.sku == "SKU-1001"

    # Same SKU allowed across organizations
    p_other = Product.objects.create(
        organization=org_b,
        sku="SKU-1001",
        name="IoT Temperature Sensor B",
    )
    assert p_other.id != p1.id

    # Duplicate SKU within same organization rejected
    with pytest.raises(IntegrityError), transaction.atomic():
        Product.objects.create(organization=org_a, sku="SKU-1001", name="Duplicate SKU")


@pytest.mark.django_db
def test_product_catalog_crud_and_cross_tenant_protection() -> None:
    org_a = Organization.objects.create(name="Catalog API A")
    org_b = Organization.objects.create(name="Catalog API B")

    inv_a = User.objects.create_user(
        email="inv@cata.test",
        password="Password123!",
        full_name="Inv Manager A",
        role=UserRole.INVENTORY_MANAGER,
        organization=org_a,
    )
    customer_a = User.objects.create_user(
        email="cust@cata.test",
        password="Password123!",
        full_name="Customer A",
        role=UserRole.CUSTOMER,
        organization=org_a,
    )
    inv_b = User.objects.create_user(
        email="inv@catb.test",
        password="Password123!",
        full_name="Inv Manager B",
        role=UserRole.INVENTORY_MANAGER,
        organization=org_b,
    )

    client = APIClient()
    client.force_authenticate(user=inv_a)

    cat_resp = client.post(
        "/api/products/categories/",
        {"name": "Packaging", "code": "pkg"},
        format="json",
    )
    assert cat_resp.status_code == 201
    cat_id = cat_resp.data["id"]

    prod_resp = client.post(
        "/api/products/",
        {
            "category": cat_id,
            "sku": "box-200",
            "name": "Corrugated Shipping Box",
            "unit_cost": "1.25",
            "selling_price": "2.50",
            "reorder_level": 50,
        },
        format="json",
    )
    assert prod_resp.status_code == 201, prod_resp.data
    assert prod_resp.data["sku"] == "BOX-200"
    prod_id = prod_resp.data["id"]

    # Customer has products:read but NOT products:write
    client.force_authenticate(user=customer_a)
    assert client.get("/api/products/").status_code == 200
    assert (
        client.post(
            "/api/products/",
            {"sku": "BOX-999", "name": "Blocked"},
            format="json",
        ).status_code
        == 403
    )

    # Tenant B cannot read or reference Tenant A category/product
    client.force_authenticate(user=inv_b)
    assert client.get(f"/api/products/{prod_id}/").status_code == 404
    cross_cat = client.post(
        "/api/products/",
        {"category": cat_id, "sku": "CROSS-1", "name": "Cross Tenant"},
        format="json",
    )
    assert cross_cat.status_code == 400


@pytest.mark.django_db
def test_sku_barcode_generation_lookup_and_svg() -> None:
    ean = generate_ean13_barcode()
    assert validate_ean13(ean)
    assert not validate_ean13("1234567890129" if ean != "1234567890129" else "1234567890128")

    org = Organization.objects.create(name="Barcode Org")
    inv = User.objects.create_user(
        email="inv@barcode.test",
        password="Password123!",
        full_name="Barcode Manager",
        role=UserRole.INVENTORY_MANAGER,
        organization=org,
    )
    client = APIClient()
    client.force_authenticate(user=inv)

    gen_resp = client.post(
        "/api/products/generate-sku/",
        {"category_code": "ELEC", "name": "Router"},
        format="json",
    )
    assert gen_resp.status_code == 200
    assert gen_resp.data["sku"].startswith("ELEC-ROUT-")
    assert validate_ean13(gen_resp.data["barcode"])

    prod_resp = client.post(
        "/api/products/",
        {
            "sku": gen_resp.data["sku"],
            "barcode": gen_resp.data["barcode"],
            "name": "Industrial Router",
        },
        format="json",
    )
    assert prod_resp.status_code == 201
    prod_id = prod_resp.data["id"]

    lookup_resp = client.get(f"/api/products/lookup-barcode/?barcode={gen_resp.data['barcode']}")
    assert lookup_resp.status_code == 200
    assert lookup_resp.data["id"] == prod_id

    svg_resp = client.get(f"/api/products/{prod_id}/barcode-svg/")
    assert svg_resp.status_code == 200
    assert b"<svg" in svg_resp.content


@pytest.mark.django_db
def test_product_csv_and_excel_import_export_validation() -> None:
    org = Organization.objects.create(name="Import Export Org")
    inv = User.objects.create_user(
        email="imp@org.test",
        password="Password123!",
        full_name="Import Manager",
        role=UserRole.INVENTORY_MANAGER,
        organization=org,
    )
    client = APIClient()
    client.force_authenticate(user=inv)

    csv_content = (
        b"sku,name,barcode,unit_cost,selling_price,reorder_level\n"
        b"IMP-001,Pallet Wrap,8901111111111,5.50,11.00,30\n"
        b"IMP-002,Steel Bolts,8902222222222,2.00,4.50,100\n"
    )
    csv_file = SimpleUploadedFile("catalog.csv", csv_content, content_type="text/csv")
    imp_resp = client.post("/api/products/import/", {"file": csv_file}, format="multipart")
    assert imp_resp.status_code == 200
    assert imp_resp.data["created"] == 2
    assert imp_resp.data["errors"] == []

    # Invalid negative cost rejected atomically without partial writes
    bad_csv = (
        b"sku,name,unit_cost\n"
        b"IMP-003,Bad Item,-5.00\n"
    )
    bad_file = SimpleUploadedFile("bad.csv", bad_csv, content_type="text/csv")
    bad_resp = client.post("/api/products/import/", {"file": bad_file}, format="multipart")
    assert bad_resp.status_code == 400
    assert len(bad_resp.data["errors"]) == 1
    assert not Product.objects.filter(organization=org, sku="IMP-003").exists()

    # Export CSV and XLSX
    exp_csv = client.get("/api/products/export/?file_format=csv")
    assert exp_csv.status_code == 200
    assert b"IMP-001" in exp_csv.content

    exp_xlsx = client.get("/api/products/export/?file_format=xlsx")
    assert exp_xlsx.status_code == 200
    assert exp_xlsx.content[:2] == b"PK"
