"""Bounded review queues and append-only decisions shared by all administrators."""
import base64
import json
from datetime import date, datetime, time, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, func, or_, select, tuple_
from sqlalchemy.orm import defer

from backend.database import SessionLocal
from backend.models import Category, Product, ProductReviewDecision as Decision, ProductReviewVersion as Version, User
from backend.schemas import BulkProductReview, ProductApprovalUpdate, ReviewSelection


def utcnow():
    return datetime.now(timezone.utc)


def resubmit(product):
    product.review_revision += 1
    product.submitted_at = utcnow()
    product.approval_status = "pending"


def snapshot(product, seller, category):
    return {"id": product.id, "name": product.name, "description": product.description,
            "price": str(product.price), "category_id": category.id, "category": category.name,
            "image_url": product.image_url, "is_active": product.is_active,
            "seller": {"id": seller.id, "name": seller.name, "email": seller.email},
            "submitted_at": product.submitted_at.isoformat(), "revision": product.review_revision}


def encode_cursor(timestamp, row_id):
    return base64.urlsafe_b64encode(json.dumps([timestamp.isoformat(), row_id]).encode()).decode()


def decode_cursor(value):
    try:
        stamp, row_id = json.loads(base64.urlsafe_b64decode(value))
        if type(row_id) is not int or not 1 <= row_id <= 2147483647:
            raise ValueError()
        return datetime.fromisoformat(stamp), row_id
    except (ValueError, TypeError, UnicodeError):
        raise HTTPException(422, "Invalid page cursor")


def prefix_or_id(name_column, id_column, value):
    # Escaped prefix matching: user-entered '%' and '_' are literal characters.
    match = func.lower(name_column).startswith(value.lower().strip(), autoescape=True)
    return or_(match, id_column == int(value)) if value.isdecimal() and int(value) <= 2147483647 else match


def date_conditions(column, start, end):
    if start and end and start > end:
        raise HTTPException(422, "Start date must be on or before end date")
    conditions = []
    if start:
        conditions.append(column >= datetime.combine(start, time.min, timezone.utc))
    if end:
        conditions.append(column <= datetime.combine(end, time.max, timezone.utc))
    return conditions


def apply_decisions(session, items, status, notes, admin):
    """Lock in ID order; all selected decisions succeed or the whole batch rolls back."""
    notes = notes.strip()
    if status == "rejected" and not notes:
        raise HTTPException(422, "Enter a rejection reason so the seller can address it")
    ids = [item.product_id for item in items]
    if len(ids) != len(set(ids)):
        raise HTTPException(422, "Select each product only once")
    products = session.scalars(select(Product).where(Product.id.in_(ids)).order_by(Product.id).with_for_update()).all()
    if len(products) != len(ids):
        raise HTTPException(404, "A selected product no longer exists; refresh the queue")
    expected = {item.product_id: item.expected_revision for item in items}
    # Validate the entire batch before adding any history or changing a status.
    for product in products:
        if product.review_revision != expected[product.id]:
            raise HTTPException(409, f"Product #{product.id} changed. Reopen its details before reviewing.")
        if product.approval_status != "pending":
            previous = session.scalar(select(Decision).join(Version).where(
                Version.product_id == product.id, Version.revision == product.review_revision))
            reviewer = previous.admin_name if previous and previous.admin_name else "an administrator (name not recorded)"
            raise HTTPException(409, f"Product #{product.id} was already {product.approval_status} by {reviewer}. Refresh the queue.")
        if not product.is_active:
            raise HTTPException(409, f"Product #{product.id} was deactivated. Refresh the queue.")
    now = utcnow()
    result = []
    for product in products:
        seller = session.get(User, product.seller_id)
        category = session.get(Category, product.category_id)
        version = Version(product_id=product.id, revision=product.review_revision,
                          seller_id=seller.id, seller_name=seller.name, product_name=product.name,
                          image_url=product.image_url, snapshot=snapshot(product, seller, category),
                          provenance="reviewed_submission")
        session.add(version)
        session.flush()
        decision = Decision(version_id=version.id, admin_id=admin.id, admin_name=admin.name,
                            previous_status=product.approval_status, decision=status, notes=notes or None,
                            reviewed_at=now, recorded_at=now)
        session.add(decision)
        product.approval_status = status
        result.append(product.id)
    session.flush()
    return result


def history_row(decision, version):
    return {"id": decision.id, "product_id": version.product_id, "product_name": version.product_name,
            "seller_id": version.seller_id, "seller_name": version.seller_name,
            "revision": version.revision, "admin_id": decision.admin_id, "admin_name": decision.admin_name,
            "previous_status": decision.previous_status, "decision": decision.decision,
            "notes": decision.notes, "reviewed_at": decision.reviewed_at,
            "recorded_at": decision.recorded_at, "provenance": version.provenance}


def build_review_router(require_role):
    router = APIRouter()
    admin_access = require_role("admin")

    @router.get("/admin/products")
    def products(
        status: str = Query("pending", pattern="^(pending|approved|rejected)$"),
        search: str = Query("", max_length=200), seller: str = Query("", max_length=100),
        seller_id: int | None = Query(None, gt=0), category_id: int | None = Query(None, gt=0),
        reviewer: str = Query("", max_length=100),
        start: date | None = None, end: date | None = None,
        cursor: str | None = Query(None, max_length=300), limit: int = Query(25, ge=1, le=50),
        current_user: User = Depends(admin_access),
    ):
        conditions = date_conditions(Product.submitted_at, start, end)
        if search.strip(): conditions.append(prefix_or_id(Product.name, Product.id, search.strip()))
        if seller.strip(): conditions.append(prefix_or_id(User.name, User.id, seller.strip()))
        if seller_id: conditions.append(Product.seller_id == seller_id)
        if category_id: conditions.append(Product.category_id == category_id)
        if reviewer.strip(): conditions.append(prefix_or_id(Decision.admin_name, Decision.admin_id, reviewer.strip()))
        conditions.append(or_(Product.approval_status != "pending", Product.is_active.is_(True)))
        base = select(Product, Category, User, Decision).select_from(Product).join(Category, Category.id == Product.category_id).join(User, User.id == Product.seller_id).outerjoin(
            Version, and_(Version.product_id == Product.id, Version.revision == Product.review_revision)
        ).outerjoin(Decision, Decision.version_id == Version.id).where(*conditions)
        with SessionLocal() as session:
            counts_query = base.with_only_columns(Product.approval_status, func.count()).group_by(Product.approval_status)
            counts = dict(session.execute(counts_query).all())
            query = base.where(Product.approval_status == status)
            if status == "pending": query = query.where(Product.is_active.is_(True))
            if cursor:
                query = query.where(tuple_(Product.submitted_at, Product.id) > decode_cursor(cursor))
            rows = session.execute(query.order_by(Product.submitted_at, Product.id).limit(limit + 1)).all()
            page = rows[:limit]
            return {"products": [
                {"id": p.id, "name": p.name, "price": str(p.price), "image_url": p.image_url,
                 "category": c.name, "approval_status": p.approval_status, "revision": p.review_revision,
                 "submitted_at": p.submitted_at, "is_active": p.is_active,
                 "seller": {"id": u.id, "name": u.name, "email": u.email},
                 "reviewed_by": d.admin_name if d else None, "admin_id": d.admin_id if d else None,
                 "reviewed_at": d.reviewed_at if d else None} for p, c, u, d in page],
                "counts": {key: counts.get(key, 0) for key in ["pending", "approved", "rejected"]},
                "next_cursor": encode_cursor(page[-1][0].submitted_at, page[-1][0].id) if len(rows) > limit else None}

    @router.get("/admin/reviews/sellers")
    def sellers(search: str = Query("", max_length=100), after: int = Query(0, ge=0),
                limit: int = Query(25, ge=1, le=50), current_user: User = Depends(admin_access)):
        # Count only the sellers in this page, rather than materializing all sellers in Python.
        pending = and_(Product.seller_id == User.id, Product.approval_status == "pending", Product.is_active.is_(True))
        query = select(User, select(func.count(Product.id)).where(pending).scalar_subquery(),
                       select(func.min(Product.submitted_at)).where(pending).scalar_subquery()).where(
                           User.id > after, select(Product.id).where(pending).exists())
        if search.strip(): query = query.where(prefix_or_id(User.name, User.id, search.strip()))
        with SessionLocal() as session:
            rows = session.execute(query.order_by(User.id).limit(limit + 1)).all()
            return {"sellers": [{"id": u.id, "name": u.name, "email": u.email, "pending": count,
                                 "oldest": oldest} for u, count, oldest in rows[:limit]],
                    "next_cursor": rows[limit - 1][0].id if len(rows) > limit else None}

    @router.get("/admin/products/{product_id}/review")
    def details(product_id: int, current_user: User = Depends(admin_access)):
        with SessionLocal() as session:
            p = session.get(Product, product_id)
            if not p: raise HTTPException(404, "Product not found")
            decision = session.scalar(select(Decision).join(Version).where(
                Version.product_id == p.id, Version.revision == p.review_revision))
            return {"product": {**snapshot(p, session.get(User, p.seller_id), session.get(Category, p.category_id)),
                                "approval_status": p.approval_status,
                                "reviewed_by": decision.admin_name if decision else None,
                                "reviewed_at": decision.reviewed_at if decision else None,
                                "notes": decision.notes if decision else None}}

    @router.put("/admin/products/{product_id}/approval")
    def approve(product_id: int, data: ProductApprovalUpdate, current_user: User = Depends(admin_access)):
        with SessionLocal() as session, session.begin():
            ids = apply_decisions(session, [ReviewSelection(product_id=product_id, expected_revision=data.expected_revision)],
                                  data.status, data.notes, current_user)
            return {"reviewed": ids}

    @router.post("/admin/reviews/bulk")
    def bulk(data: BulkProductReview, current_user: User = Depends(admin_access)):
        with SessionLocal() as session, session.begin():
            return {"reviewed": apply_decisions(session, data.items, data.status, data.notes, current_user)}

    @router.get("/admin/reviews/history")
    def history(search: str = Query("", max_length=200), seller: str = Query("", max_length=100),
                reviewer: str = Query("", max_length=100), product_id: int | None = Query(None, gt=0),
                decision: str = Query("", pattern="^(|approved|rejected)$"),
                start: date | None = None, end: date | None = None,
                cursor: str | None = Query(None, max_length=300), limit: int = Query(25, ge=1, le=50),
                current_user: User = Depends(admin_access)):
        query = select(Decision, Version).options(defer(Version.snapshot)).join(Version).where(*date_conditions(Decision.reviewed_at, start, end))
        if search.strip(): query = query.where(prefix_or_id(Version.product_name, Version.product_id, search.strip()))
        if seller.strip(): query = query.where(prefix_or_id(Version.seller_name, Version.seller_id, seller.strip()))
        if reviewer.strip(): query = query.where(prefix_or_id(Decision.admin_name, Decision.admin_id, reviewer.strip()))
        if product_id: query = query.where(Version.product_id == product_id)
        if decision: query = query.where(Decision.decision == decision)
        if cursor: query = query.where(tuple_(Decision.recorded_at, Decision.id) < decode_cursor(cursor))
        with SessionLocal() as session:
            rows = session.execute(query.order_by(Decision.recorded_at.desc(), Decision.id.desc()).limit(limit + 1)).all()
            page = rows[:limit]
            return {"history": [history_row(d, v) for d, v in page],
                    "next_cursor": encode_cursor(page[-1][0].recorded_at, page[-1][0].id) if len(rows) > limit else None}

    @router.get("/admin/reviews/history/{review_id}")
    def history_detail(review_id: int, current_user: User = Depends(admin_access)):
        with SessionLocal() as session:
            row = session.execute(select(Decision, Version).join(Version).where(Decision.id == review_id)).first()
            if not row: raise HTTPException(404, "Review not found")
            d, v = row
            return {"review": {**history_row(d, v), "snapshot": v.snapshot}}

    return router
