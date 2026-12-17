"""Explicit integration check using a disposable local PostgreSQL cluster.

Run: .venv/Scripts/python.exe tests/check_review_postgres.py
Never connects to DATABASE_URL or the application's database.
"""
import importlib.util
import faulthandler
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["DATABASE_URL"] = "sqlite://"

from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi import HTTPException
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from backend.database import Base
from backend.models import Category, Product, ProductReviewDecision as Decision, ProductReviewVersion as Version, User
from backend.product_reviews import apply_decisions
from backend.schemas import ReviewSelection


def run():
    faulthandler.dump_traceback_later(30, repeat=True)
    binary = Path(os.environ.get("REVIEW_PG_BIN", r"C:\Program Files\PostgreSQL\18\bin"))
    if not (binary / "initdb.exe").exists():
        raise SystemExit("Set REVIEW_PG_BIN to your PostgreSQL bin directory.")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix="ecommerce-review-pg-") as directory:
        folder = Path(directory).resolve()
        assert folder.is_relative_to(Path(tempfile.gettempdir()).resolve())
        cluster = folder / "data"
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

        def command(name, *args):
            print(f"Running {name}", flush=True)
            with (folder / "command.log").open("wb") as log:
                result = subprocess.run([str(binary / name), *map(str, args)], stdout=log, stderr=log,
                                        timeout=45, creationflags=flags)
            if result.returncode:
                raise RuntimeError((folder / "command.log").read_text(errors="replace"))

        command("initdb.exe", "-D", cluster, "-U", "review_test_admin", "--auth=trust", "--encoding=UTF8", "--locale=C")
        command("pg_ctl.exe", "-D", cluster, "-l", folder / "server.log", "-o", f"-h 127.0.0.1 -p {port} -F", "-w", "start")
        engine = None
        try:
            engine = create_engine(f"postgresql+psycopg://review_test_admin@127.0.0.1:{port}/postgres", connect_args={"connect_timeout": 10})
            sessions = sessionmaker(engine, expire_on_commit=False, autoflush=False)
            tables = [table for table in Base.metadata.sorted_tables if table.name not in {"product_review_versions", "product_review_decisions"}]
            Base.metadata.create_all(engine, tables=tables)
            with sessions.begin() as session:
                session.add_all([User(id=i, name=f"User {i}", email=f"{i}@test.example", password_hash="x", role="admin" if i < 3 else "seller") for i in [1, 2, 3]])
                session.add(Category(id=1, name="Test category"))
                session.flush()
                session.add_all([Product(id=i, name=f"Product {i}", price=100, seller_id=3, category_id=1,
                                        approval_status="approved" if i == 1 else "pending", is_active=True) for i in [1, 2, 3]])
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE products DROP COLUMN review_revision, DROP COLUMN submitted_at"))
            spec = importlib.util.spec_from_file_location("review_migration", ROOT / "alembic/versions/b72e19f4c603_add_product_review_history.py")
            migration = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(migration)
            with engine.begin() as connection, Operations.context(MigrationContext.configure(connection)):
                migration.upgrade()
            with sessions() as session:
                legacy = session.scalar(select(Decision))
                assert legacy.admin_id is None and legacy.reviewed_at is None
                assert session.scalar(select(Version)).provenance == "legacy_current"
            print("PASS: PostgreSQL migration and honest legacy backfill", flush=True)

            barrier = Barrier(2)
            def review(admin_id):
                barrier.wait(timeout=10)
                try:
                    with sessions.begin() as session:
                        apply_decisions(session, [ReviewSelection(product_id=2, expected_revision=1)],
                                        "approved", "Concurrent review", SimpleNamespace(id=admin_id, name=f"User {admin_id}"))
                    return 200
                except HTTPException as error:
                    return error.status_code
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(review, [1, 2]))
            assert sorted(results) == [200, 409], results
            with sessions() as session:
                assert session.scalar(select(func.count()).select_from(Decision).join(Version).where(Version.product_id == 2)) == 1
            print("PASS: concurrent admins produce exactly one decision", flush=True)

            for table in ["product_review_versions", "product_review_decisions"]:
                for statement in [f"DELETE FROM {table}", f"UPDATE {table} SET id = id"]:
                    try:
                        with engine.begin() as connection:
                            connection.execute(text(statement))
                    except DBAPIError as error:
                        assert "read-only" in str(error)
                    else:
                        raise AssertionError("History mutation was allowed")
            print("PASS: database blocks history updates and deletion", flush=True)
            with engine.begin() as connection, Operations.context(MigrationContext.configure(connection)):
                migration.downgrade()
                migration.upgrade()
            print("PASS: migration downgrade and re-upgrade in disposable database", flush=True)
        finally:
            if engine is not None: engine.dispose()
            command("pg_ctl.exe", "-D", cluster, "-m", "fast", "-w", "stop")
            faulthandler.cancel_dump_traceback_later()


if __name__ == "__main__":
    run()
