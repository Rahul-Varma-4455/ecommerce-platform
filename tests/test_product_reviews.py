"""Review HTTP flows against an isolated database; never use the application's DB."""
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("JWT_SECRET", "review-tests-only")
os.environ.setdefault("RAZORPAY_KEY_ID", "review-tests-only")
os.environ.setdefault("RAZORPAY_KEY_SECRET", "review-tests-only")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend import main, product_reviews
from backend.database import Base
from backend.models import Category, Product, ProductReviewDecision as Decision, ProductReviewVersion as Version, User


class ProductReviewTests(TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.sessions = sessionmaker(self.engine, expire_on_commit=False, autoflush=False)
        self.admin = User(id=1, name="Priya", email="priya@test.example", password_hash="x", role="admin")
        self.other_admin = User(id=2, name="Varma", email="varma@test.example", password_hash="x", role="admin")
        self.seller = User(id=3, name="ABC Electronics", email="abc@test.example", password_hash="x", role="seller")
        self.seller2 = User(id=4, name="Fashion House", email="fashion@test.example", password_hash="x", role="seller")
        self.customer = User(id=5, name="Buyer", email="buyer@test.example", password_hash="x", role="customer")
        with self.sessions.begin() as session:
            session.add_all([self.admin, self.other_admin, self.seller, self.seller2, self.customer])
            session.add(Category(id=1, name="Electronics"))
            for number in range(1, 107):
                session.add(Product(id=number, name=f"Laptop {number:03}", description="Original description",
                                    category_id=1, seller_id=3 if number % 2 else 4, price=100,
                                    approval_status="pending", is_active=True,
                                    submitted_at=datetime(2026, 1, 1, tzinfo=timezone.utc)))
        self.review_patch = patch.object(product_reviews, "SessionLocal", self.sessions)
        self.main_patch = patch.object(main, "SessionLocal", self.sessions)
        self.review_patch.start(); self.main_patch.start()
        self.addCleanup(self.review_patch.stop); self.addCleanup(self.main_patch.stop)
        self.addCleanup(main.app.dependency_overrides.clear)
        self.addCleanup(self.engine.dispose)
        self.actor = self.admin
        main.app.dependency_overrides[main.get_current_user] = lambda: self.actor
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)

    def decide(self, product=1, status="approved", revision=1, notes=""):
        return self.client.put(f"/admin/products/{product}/approval", json={
            "status": status, "expected_revision": revision, "notes": notes,
            "admin_id": 999, "admin_name": "Forged reviewer"})

    def test_full_queue_is_reachable_in_bounded_pages(self):
        seen, cursor = [], None
        while True:
            response = self.client.get("/admin/products", params={"cursor": cursor} if cursor else {})
            self.assertEqual(response.status_code, 200, response.text)
            data = response.json()
            self.assertLessEqual(len(data["products"]), 25)
            seen.extend(p["id"] for p in data["products"])
            cursor = data["next_cursor"]
            if not cursor: break
        self.assertEqual(seen, list(range(1, 107)))

    def test_seller_overview_filters_and_counts(self):
        response = self.client.get("/admin/reviews/sellers", params={"limit": 1})
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data["sellers"][0]["pending"], 53)
        second = self.client.get("/admin/reviews/sellers", params={"after": data["next_cursor"]}).json()
        self.assertEqual(second["sellers"][0]["id"], 4)
        self.assertEqual(len(self.client.get("/admin/reviews/sellers?search=abc").json()["sellers"]), 1)
        products = self.client.get("/admin/products?seller_id=3&search=Laptop&category_id=1").json()
        self.assertEqual(products["counts"]["pending"], 53)
        self.assertTrue(all(p["seller"]["id"] == 3 for p in products["products"]))

    def test_attribution_and_history_are_visible_to_other_admins(self):
        self.assertEqual(self.decide(notes="Checked details").status_code, 200)
        self.actor = self.other_admin
        data = self.client.get("/admin/reviews/history?reviewer=Priya&seller=ABC&decision=approved").json()
        row = data["history"][0]
        self.assertEqual(row["admin_id"], 1)
        self.assertEqual(row["admin_name"], "Priya")
        self.assertEqual(row["previous_status"], "pending")
        self.assertEqual(row["notes"], "Checked details")
        self.assertIsNotNone(row["reviewed_at"])
        details = self.client.get(f'/admin/reviews/history/{row["id"]}').json()["review"]
        self.assertEqual(details["snapshot"]["description"], "Original description")
        approved = self.client.get("/admin/products?status=approved&reviewer=1").json()["products"]
        self.assertEqual(approved[0]["reviewed_by"], "Priya")

    def test_rejection_requires_reason_and_seller_sees_feedback(self):
        self.assertEqual(self.decide(status="rejected", notes="  ").status_code, 422)
        self.assertEqual(self.decide(status="rejected", notes="Please correct the description").status_code, 200)
        self.actor = self.seller
        products = self.client.get("/seller/products").json()
        self.assertEqual(products[0]["review_notes"], "Please correct the description")

    def test_second_admin_cannot_overwrite_a_decision(self):
        self.assertEqual(self.decide().status_code, 200)
        self.actor = self.other_admin
        response = self.decide(status="rejected", notes="Disagree")
        self.assertEqual(response.status_code, 409)
        self.assertIn("Priya", response.json()["detail"])
        with self.sessions() as session:
            self.assertEqual(session.scalar(select(func.count()).select_from(Decision)), 1)

    def test_edit_invalidates_open_review_and_preserves_previous_snapshot(self):
        self.assertEqual(self.decide().status_code, 200)
        self.actor = self.seller
        result = self.client.put("/seller/products/1", json={"name": "Updated laptop", "description": "New details", "price": 150, "category_id": 1})
        self.assertEqual(result.status_code, 200, result.text)
        self.actor = self.other_admin
        self.assertEqual(self.decide(revision=1).status_code, 409)
        self.assertEqual(self.decide(revision=2, status="rejected", notes="Missing specifications").status_code, 200)
        history = self.client.get("/admin/reviews/history?product_id=1").json()["history"]
        self.assertEqual(len(history), 2)
        self.assertEqual([r["admin_id"] for r in history], [2, 1])
        old = self.client.get(f'/admin/reviews/history/{history[1]["id"]}').json()["review"]
        self.assertEqual(old["snapshot"]["name"], "Laptop 001")
        self.assertEqual(old["snapshot"]["price"], "100.00")

    def test_bulk_is_atomic_and_records_each_decision(self):
        self.assertEqual(self.decide().status_code, 200)
        response = self.client.post("/admin/reviews/bulk", json={"status": "approved", "items": [
            {"product_id": 2, "expected_revision": 1}, {"product_id": 1, "expected_revision": 1}]})
        self.assertEqual(response.status_code, 409)
        with self.sessions() as session:
            self.assertEqual(session.get(Product, 2).approval_status, "pending")
        response = self.client.post("/admin/reviews/bulk", json={"status": "rejected", "notes": "Missing details", "items": [
            {"product_id": 2, "expected_revision": 1}, {"product_id": 3, "expected_revision": 1}]})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(len(self.client.get("/admin/reviews/history").json()["history"]), 3)

    def test_filters_validation_and_history_pagination(self):
        self.decide(1); self.decide(2)
        first = self.client.get("/admin/reviews/history?limit=1").json()
        second = self.client.get("/admin/reviews/history", params={"limit": 1, "cursor": first["next_cursor"]}).json()
        self.assertNotEqual(first["history"][0]["id"], second["history"][0]["id"])
        self.assertEqual(len(self.client.get("/admin/reviews/history?start=2000-01-01&end=2000-01-02").json()["history"]), 0)
        for url in ["/admin/products?cursor=garbage", "/admin/products?limit=1000000",
                    "/admin/reviews/history?start=2026-12-01&end=2026-01-01"]:
            self.assertEqual(self.client.get(url).status_code, 422)
        self.assertEqual(self.client.put("/admin/products/3/approval", json={"status": "approved"}).status_code, 422)
        self.assertEqual(self.client.get("/admin/products?search=%25").json()["products"], [])

    def test_non_admins_cannot_access_review_endpoints_and_history_is_read_only(self):
        for actor in [self.seller, self.customer]:
            self.actor = actor
            for url in ["/admin/products", "/admin/products/1/review", "/admin/reviews/sellers", "/admin/reviews/history", "/admin/reviews/history/1"]:
                self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.decide().status_code, 403)
            self.assertEqual(self.client.post("/admin/reviews/bulk", json={"status": "approved", "items": [{"product_id": 1, "expected_revision": 1}]}).status_code, 403)
        self.actor = self.admin
        self.assertEqual(self.client.delete("/admin/reviews/history/1").status_code, 405)

    def test_image_replacement_preserves_reviewed_file_and_requires_new_review(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(main, "PRODUCT_IMAGE_DIR", Path(directory)):
            old = Path(directory) / "old.png"
            old.write_bytes(b"preserved image")
            with self.sessions.begin() as session:
                session.get(Product, 1).image_url = "/uploads/products/old.png"
            self.assertEqual(self.decide().status_code, 200)
            self.actor = self.seller
            response = self.client.put("/seller/products/1/image", files={"image": ("new.png", b"\x89PNG\r\n\x1a\nexample", "image/png")})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertTrue(old.exists())
            with self.sessions() as session:
                product = session.get(Product, 1)
                self.assertEqual(product.approval_status, "pending")
                self.assertEqual(product.review_revision, 2)
                self.assertEqual(session.scalar(select(Version)).image_url, "/uploads/products/old.png")
            self.assertEqual(self.client.delete("/seller/products/1/image").status_code, 200)
            self.assertTrue(old.exists())
            with self.sessions() as session:
                self.assertEqual(session.get(Product, 1).review_revision, 3)
