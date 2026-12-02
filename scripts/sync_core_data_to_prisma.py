"""Merge local source, fund, and NAV rows into the Prisma Postgres database.

The script deliberately leaves holdings, holding metrics, and profile snapshots
out of the hosted copy. It never truncates or drops destination tables.

Set PRISMA_DATABASE_URL to the Prisma *direct* PostgreSQL URL, then run:
    python scripts/sync_core_data_to_prisma.py --apply
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import defaultdict
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Engine

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import database_url
from app.models.schema import Fund, NavObservation, Source


CORE_TABLES = ("sources", "funds", "nav_observations")
GIB = 1024**3
MAX_ESTIMATED_FINAL_SIZE = int(1.75 * GIB)
FUND_BATCH = 1000
NAV_BATCH = 2000


def _sqlalchemy_url(raw: str) -> str:
    value = raw.strip()
    if value.startswith("postgres://"):
        value = "postgresql+psycopg://" + value[len("postgres://") :]
    elif value.startswith("postgresql://"):
        value = "postgresql+psycopg://" + value[len("postgresql://") :]
    if not value.startswith("postgresql+psycopg://"):
        raise RuntimeError("PRISMA_DATABASE_URL must be a PostgreSQL URL.")
    if "db.prisma.io" not in value:
        raise RuntimeError("PRISMA_DATABASE_URL must point to the Prisma Postgres host.")
    if "sslmode=" not in value:
        value += "&sslmode=require" if "?" in value else "?sslmode=require"
    return value


def _table_size(engine: Engine, table_names: tuple[str, ...] | list[str]) -> int:
    if not table_names:
        return 0
    binds = ", ".join(f":t{i}" for i in range(len(table_names)))
    params = {f"t{i}": table for i, table in enumerate(table_names)}
    with engine.connect() as conn:
        return int(
            conn.execute(
                text(
                    "SELECT COALESCE(SUM(pg_total_relation_size(to_regclass(format('%I.%I', 'public', tablename)))), 0) "
                    "FROM pg_tables WHERE schemaname='public' AND tablename IN (" + binds + ")"
                ),
                params,
            ).scalar_one()
        )


def _database_size(engine: Engine) -> int:
    with engine.connect() as conn:
        return int(conn.execute(text("SELECT pg_database_size(current_database())")).scalar_one())


def _check_destination(engine: Engine) -> None:
    inspector = inspect(engine)
    tables = set(inspector.get_table_names(schema="public"))
    missing_tables = set(CORE_TABLES) - tables
    if missing_tables:
        raise RuntimeError(
            "Prisma is missing required tables: " + ", ".join(sorted(missing_tables))
        )

    expected = {
        "sources": {column.name for column in Source.__table__.columns},
        "funds": {column.name for column in Fund.__table__.columns},
        "nav_observations": {column.name for column in NavObservation.__table__.columns},
    }
    for table in CORE_TABLES:
        actual = {column["name"] for column in inspector.get_columns(table, schema="public")}
        missing = expected[table] - actual
        if missing:
            raise RuntimeError(
                f"Prisma table {table} is missing expected columns: " + ", ".join(sorted(missing))
            )


def _upsert_sources(local: Engine, target: Engine, apply: bool) -> int:
    columns = [column.name for column in Source.__table__.columns]
    with local.connect() as src:
        rows = [dict(row) for row in src.execute(select(Source.__table__.columns)).mappings()]
    if not rows:
        return 0
    if not apply:
        return len(rows)

    stmt = insert(Source).on_conflict_do_nothing(index_elements=[Source.source_id])
    with target.begin() as dst:
        dst.execute(text("SET LOCAL lock_timeout = '5s'"))
        dst.execute(stmt, rows)
    return len(rows)


def _fund_batches(local: Engine):
    columns = [column.name for column in Fund.__table__.columns if column.name != "id"]
    with local.connect().execution_options(stream_results=True) as src:
        result = src.execute(select(Fund.__table__.columns).order_by(Fund.id)).mappings()
        batch = []
        for row in result:
            item = dict(row)
            local_id = int(item.pop("id"))
            batch.append((local_id, item))
            if len(batch) >= FUND_BATCH:
                yield batch, columns
                batch = []
        if batch:
            yield batch, columns


def _upsert_funds(local: Engine, target: Engine, apply: bool) -> dict[int, int]:
    id_map: dict[int, int] = {}
    total_rows = 0
    for batch, columns in _fund_batches(local):
        total_rows += len(batch)
        items = [row for _, row in batch]
        if not apply:
            continue
        stmt = insert(Fund).on_conflict_do_nothing(constraint="uq_fund_source_native")

        by_source: dict[str, list[str]] = defaultdict(list)
        for item in items:
            by_source[item["source_id"]].append(item["source_fund_id"])
        with target.begin() as dst:
            dst.execute(text("SET LOCAL lock_timeout = '5s'"))
            dst.execute(stmt, items)
            for source_id, source_fund_ids in by_source.items():
                found = dst.execute(
                    select(Fund.id, Fund.source_fund_id).where(
                        Fund.source_id == source_id,
                        Fund.source_fund_id.in_(source_fund_ids),
                    )
                ).all()
                remote_ids = {source_fund_id: int(remote_id) for remote_id, source_fund_id in found}
                for local_id, item in batch:
                    if item["source_id"] == source_id:
                        remote_id = remote_ids.get(item["source_fund_id"])
                        if remote_id is None:
                            raise RuntimeError("A fund row was not found after its upsert.")
                        id_map[local_id] = remote_id
        if total_rows % (FUND_BATCH * 20) == 0 or total_rows >= 187_024:
            print(f"Mapped {len(id_map):,}/{total_rows:,} local funds.", flush=True)
    return id_map


def _nav_batches(local: Engine, id_map: dict[int, int]):
    columns = [column.name for column in NavObservation.__table__.columns if column.name not in {"id", "fund_id"}]
    columns = ["fund_id", *columns]
    with local.connect().execution_options(stream_results=True) as src:
        result = src.execute(select(NavObservation.__table__.columns).order_by(NavObservation.id)).mappings()
        batch = []
        for row in result:
            item = dict(row)
            local_fund_id = int(item.pop("fund_id"))
            remote_fund_id = id_map.get(local_fund_id)
            if remote_fund_id is None:
                raise RuntimeError("A NAV observation refers to a fund that was not mapped.")
            item.pop("id")
            batch.append({"fund_id": remote_fund_id, **item})
            if len(batch) >= NAV_BATCH:
                yield batch, columns
                batch = []
        if batch:
            yield batch, columns


def _upsert_nav(local: Engine, target: Engine, id_map: dict[int, int], apply: bool) -> int:
    count = 0
    for batch, _columns in _nav_batches(local, id_map):
        count += len(batch)
        if not apply:
            continue
        stmt = insert(NavObservation).on_conflict_do_nothing(constraint="uq_nav_fund_date_currency")
        with target.begin() as dst:
            dst.execute(text("SET LOCAL lock_timeout = '5s'"))
            dst.execute(stmt, batch)
        if count % (NAV_BATCH * 20) == 0 or count >= 1_728_523:
            print(f"Merged {count:,}/1,728,523 local NAV rows.", flush=True)
    return count


def _counts(engine: Engine) -> tuple[int, int, int]:
    with engine.connect() as conn:
        return tuple(
            int(conn.execute(select(func.count()).select_from(table)).scalar_one())
            for table in (Source.__table__, Fund.__table__, NavObservation.__table__)
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="write the merged core data to Prisma")
    args = parser.parse_args()

    load_dotenv()
    raw_target = os.getenv("PRISMA_DATABASE_URL", "").strip()
    if not raw_target:
        print("PRISMA_DATABASE_URL is not set. Add the Prisma direct URL to the ignored local .env file.", file=sys.stderr)
        return 2

    local = create_engine(database_url(), pool_pre_ping=True)
    target = create_engine(_sqlalchemy_url(raw_target), pool_pre_ping=True)
    try:
        _check_destination(target)
        local_counts = _counts(local)
        target_counts = _counts(target)
        local_core_size = _table_size(local, list(CORE_TABLES))
        target_size = _database_size(target)
        estimated_final = target_size + local_core_size
        print(f"Local core rows: sources={local_counts[0]:,}, funds={local_counts[1]:,}, NAV={local_counts[2]:,}")
        print(f"Prisma currently: sources={target_counts[0]:,}, funds={target_counts[1]:,}, NAV={target_counts[2]:,}")
        print(f"Prisma size now: {target_size / GIB:.2f} GiB; conservative final estimate: {estimated_final / GIB:.2f} GiB")
        if estimated_final > MAX_ESTIMATED_FINAL_SIZE:
            raise RuntimeError("The conservative database-size estimate exceeds the safe free-plan limit; no rows were written.")
        if not args.apply:
            print("Dry run only. Use --apply to merge these tables. No data was changed.")
            return 0

        sources = _upsert_sources(local, target, apply=True)
        fund_map = _upsert_funds(local, target, apply=True)
        navs = _upsert_nav(local, target, fund_map, apply=True)
        final_counts = _counts(target)
        final_size = _database_size(target)
        print(f"Merged {sources:,} sources, {len(fund_map):,} funds, and {navs:,} NAV observations.")
        print(f"Prisma now: sources={final_counts[0]:,}, funds={final_counts[1]:,}, NAV={final_counts[2]:,}; size={final_size / GIB:.2f} GiB")
        return 0
    except Exception as error:  # keep database credentials out of exception output
        print(f"Sync stopped safely: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    finally:
        local.dispose()
        target.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
