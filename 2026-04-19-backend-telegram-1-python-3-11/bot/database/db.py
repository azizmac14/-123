from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
import sqlite3
from threading import Lock
from typing import Any

from bot.constants import ACTIVE_INGREDIENT_CODES, ALL_RECIPES, DEFAULT_POINTS, INGREDIENTS


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS points (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS ingredients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL UNIQUE,
    unit TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    point_id INTEGER NOT NULL,
    size TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK(quantity >= 0),
    unit_price REAL NOT NULL CHECK(unit_price >= 0),
    unit_cost REAL NOT NULL CHECK(unit_cost >= 0),
    total_cost REAL NOT NULL CHECK(total_cost >= 0),
    revenue REAL NOT NULL CHECK(revenue >= 0),
    profit REAL NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (point_id) REFERENCES points(id)
);

CREATE TABLE IF NOT EXISTS supplies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    point_id INTEGER NOT NULL,
    ingredient_id INTEGER NOT NULL,
    quantity REAL NOT NULL CHECK(quantity > 0),
    price_per_unit REAL NOT NULL CHECK(price_per_unit > 0),
    total_cost REAL NOT NULL CHECK(total_cost > 0),
    created_at TEXT NOT NULL,
    FOREIGN KEY (point_id) REFERENCES points(id),
    FOREIGN KEY (ingredient_id) REFERENCES ingredients(id)
);

CREATE TABLE IF NOT EXISTS writeoffs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    point_id INTEGER NOT NULL,
    ingredient_id INTEGER NOT NULL,
    quantity REAL NOT NULL CHECK(quantity > 0),
    reason TEXT NOT NULL,
    unit_cost REAL NOT NULL CHECK(unit_cost >= 0),
    total_cost REAL NOT NULL CHECK(total_cost >= 0),
    created_at TEXT NOT NULL,
    FOREIGN KEY (point_id) REFERENCES points(id),
    FOREIGN KEY (ingredient_id) REFERENCES ingredients(id)
);

CREATE TABLE IF NOT EXISTS work_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    point_id INTEGER NOT NULL,
    work_date TEXT NOT NULL,
    hours REAL NOT NULL CHECK(hours >= 0),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(point_id, work_date),
    FOREIGN KEY (point_id) REFERENCES points(id)
);
"""


class Database:
    """SQLite wrapper with async access through worker threads."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self._write_lock = Lock()

    async def initialize(self) -> None:
        await asyncio.to_thread(self._initialize_sync)

    async def get_points(self) -> list[sqlite3.Row]:
        return await asyncio.to_thread(self._get_points_sync)

    async def get_point(self, point_id: int) -> sqlite3.Row | None:
        return await asyncio.to_thread(self._get_point_sync, point_id)

    async def get_ingredients(self) -> list[sqlite3.Row]:
        return await asyncio.to_thread(self._get_ingredients_sync)

    async def get_ingredient(self, ingredient_id: int) -> sqlite3.Row | None:
        return await asyncio.to_thread(self._get_ingredient_sync, ingredient_id)

    async def get_average_price(self, point_id: int, ingredient_id: int) -> float:
        return await asyncio.to_thread(self._get_average_price_sync, point_id, ingredient_id)

    async def get_stock(self, point_id: int, ingredient_id: int) -> float:
        return await asyncio.to_thread(self._get_stock_sync, point_id, ingredient_id)

    async def add_supplies(
        self,
        point_id: int,
        ingredient_id: int,
        quantity: float,
        price_per_unit: float,
        total_cost: float,
        created_at: str,
    ) -> None:
        await asyncio.to_thread(
            self._add_supply_sync,
            point_id,
            ingredient_id,
            quantity,
            price_per_unit,
            total_cost,
            created_at,
        )

    async def get_supply_for_date(
        self,
        point_id: int,
        ingredient_id: int,
        supply_date: str,
    ) -> dict[str, float] | None:
        return await asyncio.to_thread(
            self._get_supply_for_date_sync,
            point_id,
            ingredient_id,
            supply_date,
        )

    async def replace_supply_for_date(
        self,
        point_id: int,
        ingredient_id: int,
        supply_date: str,
        quantity: float,
        price_per_unit: float,
        total_cost: float,
        created_at: str,
    ) -> None:
        await asyncio.to_thread(
            self._replace_supply_for_date_sync,
            point_id,
            ingredient_id,
            supply_date,
            quantity,
            price_per_unit,
            total_cost,
            created_at,
        )

    async def add_writeoff(
        self,
        point_id: int,
        ingredient_id: int,
        quantity: float,
        reason: str,
        unit_cost: float,
        total_cost: float,
        created_at: str,
    ) -> None:
        await asyncio.to_thread(
            self._add_writeoff_sync,
            point_id,
            ingredient_id,
            quantity,
            reason,
            unit_cost,
            total_cost,
            created_at,
        )

    async def add_sales(self, point_id: int, rows: list[dict[str, Any]], created_at: str) -> None:
        await asyncio.to_thread(self._add_sales_sync, point_id, rows, created_at)

    async def get_sales_quantities_for_date(self, point_id: int, sale_date: str) -> dict[str, int]:
        return await asyncio.to_thread(self._get_sales_quantities_for_date_sync, point_id, sale_date)

    async def replace_sales_for_date(
        self,
        point_id: int,
        sale_date: str,
        rows: list[dict[str, Any]],
        created_at: str,
    ) -> None:
        await asyncio.to_thread(
            self._replace_sales_for_date_sync,
            point_id,
            sale_date,
            rows,
            created_at,
        )

    async def upsert_work_log(
        self,
        point_id: int,
        work_date: str,
        hours: float,
        created_at: str,
        updated_at: str,
    ) -> None:
        await asyncio.to_thread(
            self._upsert_work_log_sync,
            point_id,
            work_date,
            hours,
            created_at,
            updated_at,
        )

    async def get_work_log_hours(self, point_id: int, work_date: str) -> float:
        return await asyncio.to_thread(self._get_work_log_hours_sync, point_id, work_date)

    async def get_work_logs(self, start_date: str, end_date: str) -> list[sqlite3.Row]:
        return await asyncio.to_thread(self._get_work_logs_sync, start_date, end_date)

    async def get_daily_revenue(self, start_at: str, end_at: str) -> list[sqlite3.Row]:
        return await asyncio.to_thread(self._get_daily_revenue_sync, start_at, end_at)

    async def get_point_daily_revenue(self, point_id: int, work_date: str) -> float:
        return await asyncio.to_thread(self._get_point_daily_revenue_sync, point_id, work_date)

    async def get_stock_snapshot(self, point_id: int | None = None) -> list[dict[str, Any]]:
        return await asyncio.to_thread(self._get_stock_snapshot_sync, point_id)

    async def get_sales_summary(self, start_at: str, end_at: str) -> dict[str, Any]:
        return await asyncio.to_thread(self._get_sales_summary_sync, start_at, end_at)

    async def get_writeoff_summary(self, start_at: str, end_at: str) -> dict[str, Any]:
        return await asyncio.to_thread(self._get_writeoff_summary_sync, start_at, end_at)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize_sync(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        with self._write_lock:
            with self._connect() as connection:
                self._migrate_sales_table_if_needed(connection)
                connection.executescript(SCHEMA_SQL)
                self._sync_points(connection)
                connection.executemany(
                    """
                    INSERT INTO ingredients (code, name, unit)
                    VALUES (?, ?, ?)
                    ON CONFLICT(code) DO UPDATE SET
                        name = excluded.name,
                        unit = excluded.unit
                    """,
                    [
                        (ingredient["code"], ingredient["name"], ingredient["unit"])
                        for ingredient in INGREDIENTS
                    ],
                )
                connection.commit()

    def _migrate_sales_table_if_needed(self, connection: sqlite3.Connection) -> None:
        row = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'sales'",
        ).fetchone()
        if row is None or row["sql"] is None:
            return

        if "CHECK(size IN ('S', 'M', 'L'))" not in row["sql"]:
            return

        connection.executescript(
            """
            ALTER TABLE sales RENAME TO sales_old;

            CREATE TABLE sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                point_id INTEGER NOT NULL,
                size TEXT NOT NULL,
                quantity INTEGER NOT NULL CHECK(quantity >= 0),
                unit_price REAL NOT NULL CHECK(unit_price >= 0),
                unit_cost REAL NOT NULL CHECK(unit_cost >= 0),
                total_cost REAL NOT NULL CHECK(total_cost >= 0),
                revenue REAL NOT NULL CHECK(revenue >= 0),
                profit REAL NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (point_id) REFERENCES points(id)
            );

            INSERT INTO sales (
                id, point_id, size, quantity, unit_price, unit_cost, total_cost, revenue, profit, created_at
            )
            SELECT
                id, point_id, size, quantity, unit_price, unit_cost, total_cost, revenue, profit, created_at
            FROM sales_old;

            DROP TABLE sales_old;
            """
        )

    def _sync_points(self, connection: sqlite3.Connection) -> None:
        point_rows = connection.execute("SELECT id, name FROM points ORDER BY id").fetchall()

        while len(point_rows) < len(DEFAULT_POINTS):
            placeholder_name = f"__point_placeholder_{len(point_rows) + 1}__"
            connection.execute("INSERT INTO points (name) VALUES (?)", (placeholder_name,))
            point_rows = connection.execute("SELECT id, name FROM points ORDER BY id").fetchall()

        active_rows = point_rows[: len(DEFAULT_POINTS)]
        archived_rows = point_rows[len(DEFAULT_POINTS) :]

        for index, row in enumerate(active_rows):
            connection.execute(
                "UPDATE points SET name = ? WHERE id = ?",
                (f"__active_point_{index}__", row["id"]),
            )

        for row in archived_rows:
            if row["name"] in DEFAULT_POINTS:
                connection.execute(
                    "UPDATE points SET name = ? WHERE id = ?",
                    (f"__archived_point_{row['id']}__", row["id"]),
                )

        for index, row in enumerate(active_rows):
            connection.execute(
                "UPDATE points SET name = ? WHERE id = ?",
                (DEFAULT_POINTS[index], row["id"]),
            )

        for row in archived_rows:
            if not self._point_has_activity(connection, row["id"]):
                connection.execute("DELETE FROM points WHERE id = ?", (row["id"],))

    def _point_has_activity(self, connection: sqlite3.Connection, point_id: int) -> bool:
        for table_name in ("sales", "supplies", "writeoffs", "work_logs"):
            row = connection.execute(
                f"SELECT EXISTS(SELECT 1 FROM {table_name} WHERE point_id = ? LIMIT 1)",
                (point_id,),
            ).fetchone()
            if row and int(row[0]) == 1:
                return True
        return False

    def _get_points_sync(self) -> list[sqlite3.Row]:
        with self._connect() as connection:
            return connection.execute(
                "SELECT id, name FROM points ORDER BY id LIMIT ?",
                (len(DEFAULT_POINTS),),
            ).fetchall()

    def _get_point_sync(self, point_id: int) -> sqlite3.Row | None:
        with self._connect() as connection:
            return connection.execute(
                "SELECT id, name FROM points WHERE id = ?",
                (point_id,),
            ).fetchone()

    def _get_ingredients_sync(self) -> list[sqlite3.Row]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, code, name, unit FROM ingredients",
            ).fetchall()

        order_map = {code: index for index, code in enumerate(ACTIVE_INGREDIENT_CODES)}
        filtered_rows = [row for row in rows if row["code"] in order_map]
        return sorted(filtered_rows, key=lambda row: order_map[row["code"]])

    def _get_ingredient_sync(self, ingredient_id: int) -> sqlite3.Row | None:
        with self._connect() as connection:
            return connection.execute(
                "SELECT id, code, name, unit FROM ingredients WHERE id = ?",
                (ingredient_id,),
            ).fetchone()

    def _get_average_price_sync(self, point_id: int, ingredient_id: int) -> float:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT
                    COALESCE(SUM(total_cost), 0) AS total_cost,
                    COALESCE(SUM(quantity), 0) AS total_quantity
                FROM supplies
                WHERE point_id = ? AND ingredient_id = ?
                """,
                (point_id, ingredient_id),
            ).fetchone()

        total_quantity = float(row["total_quantity"])
        if total_quantity <= 0:
            return 0.0
        return float(row["total_cost"]) / total_quantity

    def _get_stock_sync(self, point_id: int, ingredient_id: int) -> float:
        with self._connect() as connection:
            ingredient = connection.execute(
                "SELECT id, code FROM ingredients WHERE id = ?",
                (ingredient_id,),
            ).fetchone()
            if ingredient is None:
                return 0.0

            supplied_row = connection.execute(
                """
                SELECT COALESCE(SUM(quantity), 0) AS total_quantity
                FROM supplies
                WHERE point_id = ? AND ingredient_id = ?
                """,
                (point_id, ingredient_id),
            ).fetchone()

            writeoff_row = connection.execute(
                """
                SELECT COALESCE(SUM(quantity), 0) AS total_quantity
                FROM writeoffs
                WHERE point_id = ? AND ingredient_id = ?
                """,
                (point_id, ingredient_id),
            ).fetchone()

            sales_rows = connection.execute(
                """
                SELECT size, COALESCE(SUM(quantity), 0) AS total_quantity
                FROM sales
                WHERE point_id = ?
                GROUP BY size
                """,
                (point_id,),
            ).fetchall()

        consumed = 0.0
        for sale_row in sales_rows:
            consumed += ALL_RECIPES.get(sale_row["size"], {}).get(ingredient["code"], 0.0) * float(
                sale_row["total_quantity"]
            )

        balance = (
            float(supplied_row["total_quantity"])
            - consumed
            - float(writeoff_row["total_quantity"])
        )
        return 0.0 if abs(balance) < 1e-9 else balance

    def _add_supply_sync(
        self,
        point_id: int,
        ingredient_id: int,
        quantity: float,
        price_per_unit: float,
        total_cost: float,
        created_at: str,
    ) -> None:
        with self._write_lock:
            with self._connect() as connection:
                connection.execute(
                    """
                    INSERT INTO supplies (
                        point_id, ingredient_id, quantity, price_per_unit, total_cost, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (point_id, ingredient_id, quantity, price_per_unit, total_cost, created_at),
                )
                connection.commit()

    def _get_supply_for_date_sync(
        self,
        point_id: int,
        ingredient_id: int,
        supply_date: str,
    ) -> dict[str, float] | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT
                    COALESCE(SUM(quantity), 0) AS total_quantity,
                    COALESCE(SUM(total_cost), 0) AS total_cost
                FROM supplies
                WHERE point_id = ? AND ingredient_id = ? AND substr(created_at, 1, 10) = ?
                """,
                (point_id, ingredient_id, supply_date),
            ).fetchone()

        total_quantity = float(row["total_quantity"])
        total_cost = float(row["total_cost"])
        if total_quantity <= 0:
            return None

        return {
            "quantity": total_quantity,
            "total_cost": total_cost,
            "price_per_unit": total_cost / total_quantity,
        }

    def _replace_supply_for_date_sync(
        self,
        point_id: int,
        ingredient_id: int,
        supply_date: str,
        quantity: float,
        price_per_unit: float,
        total_cost: float,
        created_at: str,
    ) -> None:
        with self._write_lock:
            with self._connect() as connection:
                connection.execute(
                    """
                    DELETE FROM supplies
                    WHERE point_id = ? AND ingredient_id = ? AND substr(created_at, 1, 10) = ?
                    """,
                    (point_id, ingredient_id, supply_date),
                )

                if quantity > 0:
                    connection.execute(
                        """
                        INSERT INTO supplies (
                            point_id, ingredient_id, quantity, price_per_unit, total_cost, created_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            point_id,
                            ingredient_id,
                            quantity,
                            price_per_unit,
                            total_cost,
                            created_at,
                        ),
                    )

                connection.commit()

    def _add_writeoff_sync(
        self,
        point_id: int,
        ingredient_id: int,
        quantity: float,
        reason: str,
        unit_cost: float,
        total_cost: float,
        created_at: str,
    ) -> None:
        with self._write_lock:
            with self._connect() as connection:
                connection.execute(
                    """
                    INSERT INTO writeoffs (
                        point_id, ingredient_id, quantity, reason, unit_cost, total_cost, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (point_id, ingredient_id, quantity, reason, unit_cost, total_cost, created_at),
                )
                connection.commit()

    def _add_sales_sync(self, point_id: int, rows: list[dict[str, Any]], created_at: str) -> None:
        if not rows:
            return

        prepared_rows = [
            (
                point_id,
                row["size"],
                row["quantity"],
                row["unit_price"],
                row["unit_cost"],
                row["total_cost"],
                row["revenue"],
                row["profit"],
                created_at,
            )
            for row in rows
        ]

        with self._write_lock:
            with self._connect() as connection:
                connection.executemany(
                    """
                    INSERT INTO sales (
                        point_id, size, quantity, unit_price, unit_cost, total_cost, revenue, profit, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    prepared_rows,
                )
                connection.commit()

    def _get_sales_quantities_for_date_sync(self, point_id: int, sale_date: str) -> dict[str, int]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT size, COALESCE(SUM(quantity), 0) AS total_quantity
                FROM sales
                WHERE point_id = ? AND substr(created_at, 1, 10) = ?
                GROUP BY size
                """,
                (point_id, sale_date),
            ).fetchall()

        return {row["size"]: int(row["total_quantity"]) for row in rows}

    def _replace_sales_for_date_sync(
        self,
        point_id: int,
        sale_date: str,
        rows: list[dict[str, Any]],
        created_at: str,
    ) -> None:
        with self._write_lock:
            with self._connect() as connection:
                connection.execute(
                    """
                    DELETE FROM sales
                    WHERE point_id = ? AND substr(created_at, 1, 10) = ?
                    """,
                    (point_id, sale_date),
                )

                if rows:
                    prepared_rows = [
                        (
                            point_id,
                            row["size"],
                            row["quantity"],
                            row["unit_price"],
                            row["unit_cost"],
                            row["total_cost"],
                            row["revenue"],
                            row["profit"],
                            created_at,
                        )
                        for row in rows
                    ]

                    connection.executemany(
                        """
                        INSERT INTO sales (
                            point_id, size, quantity, unit_price, unit_cost, total_cost, revenue, profit, created_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        prepared_rows,
                    )

                connection.commit()

    def _upsert_work_log_sync(
        self,
        point_id: int,
        work_date: str,
        hours: float,
        created_at: str,
        updated_at: str,
    ) -> None:
        with self._write_lock:
            with self._connect() as connection:
                connection.execute(
                    """
                    INSERT INTO work_logs (point_id, work_date, hours, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(point_id, work_date) DO UPDATE SET
                        hours = excluded.hours,
                        updated_at = excluded.updated_at
                    """,
                    (point_id, work_date, hours, created_at, updated_at),
                )
                connection.commit()

    def _get_work_log_hours_sync(self, point_id: int, work_date: str) -> float:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT COALESCE(hours, 0) AS hours
                FROM work_logs
                WHERE point_id = ? AND work_date = ?
                """,
                (point_id, work_date),
            ).fetchone()

        if row is None:
            return 0.0
        return float(row["hours"])

    def _get_work_logs_sync(self, start_date: str, end_date: str) -> list[sqlite3.Row]:
        with self._connect() as connection:
            return connection.execute(
                """
                SELECT point_id, work_date, hours
                FROM work_logs
                WHERE work_date >= ? AND work_date < ?
                ORDER BY work_date, point_id
                """,
                (start_date, end_date),
            ).fetchall()

    def _get_daily_revenue_sync(self, start_at: str, end_at: str) -> list[sqlite3.Row]:
        with self._connect() as connection:
            return connection.execute(
                """
                SELECT
                    point_id,
                    substr(created_at, 1, 10) AS sale_date,
                    COALESCE(SUM(revenue), 0) AS revenue
                FROM sales
                WHERE created_at >= ? AND created_at < ?
                GROUP BY point_id, sale_date
                ORDER BY sale_date, point_id
                """,
                (start_at, end_at),
            ).fetchall()

    def _get_point_daily_revenue_sync(self, point_id: int, work_date: str) -> float:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT COALESCE(SUM(revenue), 0) AS revenue
                FROM sales
                WHERE point_id = ? AND substr(created_at, 1, 10) = ?
                """,
                (point_id, work_date),
            ).fetchone()

        return float(row["revenue"])

    def _get_stock_snapshot_sync(self, point_id: int | None = None) -> list[dict[str, Any]]:
        with self._connect() as connection:
            if point_id is None:
                points = connection.execute(
                    "SELECT id, name FROM points ORDER BY id LIMIT ?",
                    (len(DEFAULT_POINTS),),
                ).fetchall()
            else:
                points = connection.execute(
                    "SELECT id, name FROM points WHERE id = ?",
                    (point_id,),
                ).fetchall()

            ingredients = self._get_ingredients_sync()

            supply_map = {
                (row["point_id"], row["ingredient_id"]): float(row["total_quantity"])
                for row in connection.execute(
                    """
                    SELECT point_id, ingredient_id, COALESCE(SUM(quantity), 0) AS total_quantity
                    FROM supplies
                    GROUP BY point_id, ingredient_id
                    """
                ).fetchall()
            }

            writeoff_map = {
                (row["point_id"], row["ingredient_id"]): float(row["total_quantity"])
                for row in connection.execute(
                    """
                    SELECT point_id, ingredient_id, COALESCE(SUM(quantity), 0) AS total_quantity
                    FROM writeoffs
                    GROUP BY point_id, ingredient_id
                    """
                ).fetchall()
            }

            sales_rows = connection.execute(
                """
                SELECT point_id, size, COALESCE(SUM(quantity), 0) AS total_quantity
                FROM sales
                GROUP BY point_id, size
                """
            ).fetchall()

        ingredient_ids = {row["code"]: row["id"] for row in ingredients}
        consumption_map: dict[tuple[int, int], float] = defaultdict(float)
        for sale_row in sales_rows:
            for code, quantity in ALL_RECIPES.get(sale_row["size"], {}).items():
                ingredient_id = ingredient_ids.get(code)
                if ingredient_id is None:
                    continue
                consumption_map[(sale_row["point_id"], ingredient_id)] += quantity * float(
                    sale_row["total_quantity"]
                )

        snapshot: list[dict[str, Any]] = []
        for point in points:
            for ingredient in ingredients:
                key = (point["id"], ingredient["id"])
                supplied = supply_map.get(key, 0.0)
                consumed = consumption_map.get(key, 0.0)
                written_off = writeoff_map.get(key, 0.0)
                balance = supplied - consumed - written_off
                if abs(balance) < 1e-9:
                    balance = 0.0

                snapshot.append(
                    {
                        "point_id": point["id"],
                        "point_name": point["name"],
                        "ingredient_id": ingredient["id"],
                        "ingredient_code": ingredient["code"],
                        "ingredient_name": ingredient["name"],
                        "unit": ingredient["unit"],
                        "supplied": supplied,
                        "consumed": consumed,
                        "writeoff": written_off,
                        "balance": balance,
                    }
                )

        return snapshot

    def _get_sales_summary_sync(self, start_at: str, end_at: str) -> dict[str, Any]:
        with self._connect() as connection:
            totals = connection.execute(
                """
                SELECT
                    COALESCE(SUM(quantity), 0) AS total_items,
                    COALESCE(SUM(revenue), 0) AS total_revenue,
                    COALESCE(SUM(total_cost), 0) AS total_cost,
                    COALESCE(SUM(profit), 0) AS total_profit
                FROM sales
                WHERE created_at >= ? AND created_at < ?
                """,
                (start_at, end_at),
            ).fetchone()

            by_point = connection.execute(
                """
                WITH active_points AS (
                    SELECT id, name
                    FROM points
                    ORDER BY id
                    LIMIT ?
                )
                SELECT
                    p.id AS point_id,
                    p.name AS point_name,
                    COALESCE(SUM(s.quantity), 0) AS total_items,
                    COALESCE(SUM(s.revenue), 0) AS total_revenue,
                    COALESCE(SUM(s.total_cost), 0) AS total_cost,
                    COALESCE(SUM(s.profit), 0) AS total_profit
                FROM active_points p
                LEFT JOIN sales s
                    ON s.point_id = p.id
                    AND s.created_at >= ?
                    AND s.created_at < ?
                GROUP BY p.id, p.name
                ORDER BY p.id
                """,
                (len(DEFAULT_POINTS), start_at, end_at),
            ).fetchall()

        return {
            "totals": {
                "items": int(totals["total_items"]),
                "revenue": float(totals["total_revenue"]),
                "cost": float(totals["total_cost"]),
                "profit": float(totals["total_profit"]),
            },
            "by_point": [
                {
                    "point_id": int(row["point_id"]),
                    "point_name": row["point_name"],
                    "items": int(row["total_items"]),
                    "revenue": float(row["total_revenue"]),
                    "cost": float(row["total_cost"]),
                    "profit": float(row["total_profit"]),
                }
                for row in by_point
            ],
        }

    def _get_writeoff_summary_sync(self, start_at: str, end_at: str) -> dict[str, Any]:
        with self._connect() as connection:
            totals = connection.execute(
                """
                SELECT COALESCE(SUM(total_cost), 0) AS total_loss
                FROM writeoffs
                WHERE created_at >= ? AND created_at < ?
                """,
                (start_at, end_at),
            ).fetchone()

            by_point = connection.execute(
                """
                WITH active_points AS (
                    SELECT id, name
                    FROM points
                    ORDER BY id
                    LIMIT ?
                )
                SELECT
                    p.id AS point_id,
                    p.name AS point_name,
                    COALESCE(SUM(w.total_cost), 0) AS total_loss
                FROM active_points p
                LEFT JOIN writeoffs w
                    ON w.point_id = p.id
                    AND w.created_at >= ?
                    AND w.created_at < ?
                GROUP BY p.id, p.name
                ORDER BY p.id
                """,
                (len(DEFAULT_POINTS), start_at, end_at),
            ).fetchall()

        return {
            "total_loss": float(totals["total_loss"]),
            "by_point": [
                {
                    "point_id": int(row["point_id"]),
                    "point_name": row["point_name"],
                    "loss": float(row["total_loss"]),
                }
                for row in by_point
            ],
        }


def make_timestamp(now: datetime | None = None) -> str:
    moment = now or datetime.now()
    return moment.strftime("%Y-%m-%d %H:%M:%S")


def make_date_value(day: date | None = None) -> str:
    current_day = day or date.today()
    return current_day.isoformat()


def make_sales_timestamp(day: date) -> str:
    return f"{day.isoformat()} 12:00:00"


def make_supply_timestamp(day: date) -> str:
    return f"{day.isoformat()} 09:00:00"
