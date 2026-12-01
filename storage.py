"""SQLite persistence for query definitions and the observations from each run."""

from contextlib import contextmanager
from datetime import datetime
from functools import lru_cache
from ipaddress import ip_network
import json
import math
import sqlite3

from queries import UTC, parse_utc


FIELDS = (
    "dump_type", "kind", "record_timestamp", "project", "collector", "router_name",
    "router_ip", "peer_asn", "peer_ip", "prefix", "next_hop", "as_path", "origin",
    "communities", "old_state", "new_state",
)
BUCKETS = 24
PREFIX = "NULLIF(json_extract(fields, '$[9]'), '')"
ORIGIN = "NULLIF(json_extract(fields, '$[12]'), '')"
COLLECTOR = "json_extract(fields, '$[4]')"
ORIGIN_ASN = f"""CASE WHEN {ORIGIN} NOT GLOB '*[^0-9]*' THEN CAST({ORIGIN} AS INTEGER) END"""
SORTS = {"time": "timestamp", "prefix": f"network_key({PREFIX})",
         "origin": ORIGIN_ASN, "collector": f"{COLLECTOR} COLLATE NOCASE"}


@lru_cache(maxsize=2048)
def network_key(prefix):
    if prefix is None:
        return None
    try:
        network = ip_network(prefix, strict=False)
    except ValueError:
        return None
    return bytes([network.version]) + network.network_address.packed + bytes([network.prefixlen])


@contextmanager
def connect(path):
    database = sqlite3.connect(path, timeout=10)
    database.row_factory = sqlite3.Row
    database.create_function("network_key", 1, network_key, deterministic=True)
    database.execute("PRAGMA foreign_keys = ON")
    try:
        with database:
            yield database
    finally:
        database.close()


def initialize(path):
    with connect(path) as database:
        database.executescript("""
            PRAGMA journal_mode = WAL;
            CREATE TABLE IF NOT EXISTS favorites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                query TEXT NOT NULL,
                updated TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY,
                created TEXT NOT NULL,
                label TEXT NOT NULL,
                query TEXT NOT NULL,
                command TEXT NOT NULL,
                status TEXT NOT NULL,
                message TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS observations (
                id INTEGER PRIMARY KEY,
                run_id TEXT NOT NULL REFERENCES runs(id),
                timestamp REAL NOT NULL,
                kind TEXT NOT NULL,
                fields TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS observations_run ON observations(run_id, id);
            CREATE INDEX IF NOT EXISTS observations_timeline ON observations(run_id, kind, timestamp);
            UPDATE runs SET status = 'interrupted', message = 'The app was stopped during this run.'
            WHERE status = 'running';
        """)


def decode_query(row):
    result = dict(row)
    result["query"] = json.loads(result["query"])
    return result


def window(query):
    start = parse_utc(query["start"]).timestamp()
    end = parse_utc(query["end"]).timestamp()
    width = max(1, math.ceil((end - start + 1) / BUCKETS))
    return start, end, width


def stamp(seconds):
    return datetime.fromtimestamp(seconds, UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def observation(row, decode_communities):
    fields = dict(zip(FIELDS, json.loads(row["fields"])))
    return {"utc": stamp(row["timestamp"]), **fields,
            "community_notes": decode_communities(fields["communities"])}


def prefix_summary(database, run_id):
    return database.execute("""
        WITH observations_by_peer AS (
            SELECT json_extract(fields, '$[9]') AS prefix,
                   json_extract(fields, '$[3]') AS project,
                   json_extract(fields, '$[4]') AS collector,
                   json_extract(fields, '$[7]') AS peer_asn,
                   json_extract(fields, '$[8]') AS peer_ip,
                   COUNT(*) AS observations,
                   MIN(timestamp) AS first_seen,
                   MAX(timestamp) AS last_seen
            FROM observations
            WHERE run_id = ? AND json_extract(fields, '$[9]') <> ''
            GROUP BY prefix, project, collector, peer_asn, peer_ip
        )
        SELECT prefix, SUM(observations), COUNT(*) AS collector_peer_pairs,
               COUNT(DISTINCT peer_asn), MIN(first_seen), MAX(last_seen)
        FROM observations_by_peer
        GROUP BY prefix
        ORDER BY MIN(first_seen), prefix
    """, (run_id,))


def result_page(database, run, filters, offset, sort, direction, decode_communities):
    start, end, width = window(run["query"])
    bins = [
        {"start": stamp(start + index * width),
         "end": stamp(min(end + 1, start + (index + 1) * width)),
         "A": 0, "W": 0, "R": 0}
        for index in range(min(BUCKETS, math.ceil((end - start + 1) / width)))
    ]
    grouped = database.execute("""
        SELECT CAST((timestamp - ?) / ? AS INTEGER) AS bucket, kind, COUNT(*) AS count
        FROM observations
        WHERE run_id = ?
        GROUP BY bucket, kind
    """, (start, width, run["id"]))
    totals = {"A": 0, "W": 0, "R": 0}
    for row in grouped:
        totals[row["kind"]] += row["count"]
        if 0 <= row["bucket"] < len(bins):
            bins[row["bucket"]][row["kind"]] += row["count"]

    unique_counts = database.execute(f"""
        SELECT COUNT(DISTINCT {PREFIX}), COUNT(DISTINCT {ORIGIN_ASN})
        FROM observations WHERE run_id = ?
    """, (run["id"],)).fetchone()
    totals.update(prefixes=unique_counts[0], origins=unique_counts[1])

    conditions = ["run_id = ?"]
    values = [run["id"]]
    kind, bucket = filters["kind"], filters["bucket"]
    if kind:
        conditions.append("kind = ?")
        values.append(kind)
    if bucket is not None:
        conditions.append("timestamp >= ? AND timestamp < ?")
        values.extend((start + bucket * width, start + (bucket + 1) * width))
    for key, condition in (
        ("prefix", f"{PREFIX} = ?"), ("origin", f"{ORIGIN_ASN} = ?"),
        ("collector", f"{COLLECTOR} = ? COLLATE NOCASE"),
        ("from", "timestamp >= ?"), ("through", "timestamp < ?"),
    ):
        if filters[key] is not None:
            conditions.append(condition)
            values.append(filters[key])
    filter_sql = " AND ".join(conditions)
    count = database.execute(f"SELECT COUNT(*) FROM observations WHERE {filter_sql}", values).fetchone()[0]
    rows = database.execute(f"""
        SELECT timestamp, fields FROM observations WHERE {filter_sql}
        ORDER BY {SORTS[sort]} {direction} NULLS LAST, id LIMIT 50 OFFSET ?
    """, [*values, offset])
    return {"bins": bins, "totals": totals, "count": count,
            "rows": [observation(row, decode_communities) for row in rows]}
