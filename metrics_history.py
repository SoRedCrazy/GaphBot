"""
Historique des métriques - Stockage SQLite pour les données temporelles
"""
import sqlite3
import json
import logging
import os
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

DEFAULT_DB_PATH = os.environ.get("METRICS_DB_PATH", "metrics_history.db")


class MetricsHistory:
    """Stocke et récupère l'historique des métriques dans SQLite"""

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _init_db(self):
        """Crée les tables si elles n'existent pas"""
        conn = self._get_conn()
        try:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    server_type TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    cpu_percent REAL,
                    memory_percent REAL,
                    memory_used REAL,
                    memory_total REAL,
                    swap_percent REAL,
                    disk_percent REAL,
                    load_1m REAL,
                    uptime_seconds INTEGER,
                    raw_data TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_metrics_server_timestamp
                    ON metrics(server_type, timestamp);

                CREATE TABLE IF NOT EXISTS vm_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    server_type TEXT NOT NULL,
                    vmid INTEGER NOT NULL,
                    vm_name TEXT,
                    vm_type TEXT,
                    timestamp TEXT NOT NULL,
                    cpu_percent REAL,
                    memory_percent REAL,
                    memory_used REAL,
                    disk_read REAL,
                    disk_write REAL,
                    net_rx REAL,
                    net_tx REAL,
                    raw_data TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_vm_metrics_timestamp
                    ON vm_metrics(server_type, vmid, timestamp);
            """)
            conn.commit()
            logger.info(f"📦 Base de données initialisée: {self.db_path}")
        finally:
            conn.close()

    def store_metrics(self, server_type: str, metrics: dict):
        """Stocke les métriques d'un serveur"""
        if not metrics:
            return

        conn = self._get_conn()
        try:
            # Extraire les valeurs clés
            cpu = metrics.get("cpu", {})
            mem = metrics.get("memory", {})
            swap = metrics.get("swap", {})

            # Pour les disques, prendre la moyenne ou le premier
            disk_pct = 0.0
            disks = metrics.get("disks", [])
            if disks:
                disk_pct = sum(d.get("used_percent", 0) for d in disks) / len(disks)

            conn.execute(
                """INSERT INTO metrics
                   (server_type, timestamp, cpu_percent, memory_percent,
                    memory_used, memory_total, swap_percent, disk_percent,
                    load_1m, uptime_seconds, raw_data)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    server_type,
                    metrics.get("timestamp", datetime.now().isoformat()),
                    cpu.get("usage_percent"),
                    mem.get("used_percent"),
                    mem.get("used"),
                    mem.get("total"),
                    swap.get("used_percent"),
                    disk_pct,
                    cpu.get("load", {}).get("1m"),
                    metrics.get("uptime_seconds"),
                    json.dumps(metrics, default=str)
                )
            )
            conn.commit()
        finally:
            conn.close()

    def store_vm_metrics(self, server_type: str, vm_data: list):
        """Stocke les métriques VM/LXC"""
        if not vm_data:
            return

        conn = self._get_conn()
        try:
            for vm in vm_data:
                raw = vm.get("raw", {})
                cpu = vm.get("cpu", {})
                mem = vm.get("memory", {})
                disk = vm.get("disk", {})
                net = vm.get("network", {})

                conn.execute(
                    """INSERT INTO vm_metrics
                       (server_type, vmid, vm_name, vm_type, timestamp,
                        cpu_percent, memory_percent, memory_used,
                        disk_read, disk_write, net_rx, net_tx, raw_data)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        server_type,
                        vm.get("vmid"),
                        vm.get("name"),
                        vm.get("type", "unknown"),
                        datetime.now().isoformat(),
                        cpu.get("usage_percent"),
                        mem.get("used_percent"),
                        mem.get("used"),
                        disk.get("read"),
                        disk.get("write"),
                        net.get("rx"),
                        net.get("tx"),
                        json.dumps(vm, default=str)
                    )
                )
            conn.commit()
        finally:
            conn.close()

    def get_history(self, server_type: str, hours: int = 24) -> list:
        """Récupère l'historique des métriques pour un serveur"""
        since = (datetime.now() - timedelta(hours=hours)).isoformat()
        conn = self._get_conn()
        try:
            rows = conn.execute(
                """SELECT timestamp, cpu_percent, memory_percent, memory_used,
                         memory_total, swap_percent, disk_percent, load_1m
                   FROM metrics
                   WHERE server_type = ? AND timestamp >= ?
                   ORDER BY timestamp ASC""",
                (server_type, since)
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def get_vm_history(self, server_type: str, vmid: int, hours: int = 24) -> list:
        """Récupère l'historique des métriques d'une VM"""
        since = (datetime.now() - timedelta(hours=hours)).isoformat()
        conn = self._get_conn()
        try:
            rows = conn.execute(
                """SELECT timestamp, cpu_percent, memory_percent, memory_used,
                         disk_read, disk_write, net_rx, net_tx
                   FROM vm_metrics
                   WHERE server_type = ? AND vmid = ? AND timestamp >= ?
                   ORDER BY timestamp ASC""",
                (server_type, vmid, since)
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def cleanup(self, keep_hours: int = 168):
        """Supprime les données plus anciennes que keep_hours (par défaut 7 jours)"""
        since = (datetime.now() - timedelta(hours=keep_hours)).isoformat()
        conn = self._get_conn()
        try:
            conn.execute("DELETE FROM metrics WHERE timestamp < ?", (since,))
            conn.execute("DELETE FROM vm_metrics WHERE timestamp < ?", (since,))
            deleted = conn.total_changes
            conn.commit()
            if deleted > 0:
                logger.info(f"🧹 {deleted} anciennes entrées supprimées")
        finally:
            conn.close()

    def get_stats(self, server_type: str, hours: int = 24) -> dict:
        """Récupère les statistiques (min, max, moyenne) sur une période"""
        since = (datetime.now() - timedelta(hours=hours)).isoformat()
        conn = self._get_conn()
        try:
            row = conn.execute(
                """SELECT
                       COUNT(*) as count,
                       MIN(cpu_percent) as cpu_min,
                       MAX(cpu_percent) as cpu_max,
                       AVG(cpu_percent) as cpu_avg,
                       MIN(memory_percent) as mem_min,
                       MAX(memory_percent) as mem_max,
                       AVG(memory_percent) as mem_avg,
                       MIN(load_1m) as load_min,
                       MAX(load_1m) as load_max,
                       AVG(load_1m) as load_avg
                   FROM metrics
                   WHERE server_type = ? AND timestamp >= ?""",
                (server_type, since)
            ).fetchone()
            return dict(row) if row else {}
        finally:
            conn.close()
