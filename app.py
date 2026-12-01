"""Local Flask entry point for the BGP Workbench."""

import argparse
import csv
import fcntl
from io import StringIO
from ipaddress import ip_network
import json
import os
from pathlib import Path
import shutil
import sqlite3

from flask import Flask, Response, abort, jsonify, render_template, request, stream_with_context
from werkzeug.exceptions import HTTPException

from communities import create_decoder
from queries import bounded_int, parse_utc, utc_now, utc_text, validate
from runner import Runner
from storage import (
    BUCKETS, FIELDS, SORTS, connect, decode_query, initialize, observation, prefix_summary, result_page, stamp,
)


def csv_cell(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def is_raspberry_pi():
    for model in ("/proc/device-tree/model", "/sys/firmware/devicetree/base/model"):
        try:
            return b"Raspberry Pi" in Path(model).read_bytes()
        except OSError:
            continue
    return False


def create_app(database_path=None, executable=None):
    state_dir = Path(os.environ.get("BGP_WORKBENCH_DIR", Path(__file__).resolve().parent / "data"))
    path = Path(database_path) if database_path else state_dir / "workbench.sqlite3"
    path.parent.mkdir(parents=True, exist_ok=True)
    initialize(path)
    pi = is_raspberry_pi()
    cap = bounded_int(os.environ.get("BGP_MAX_COLLECTORS", "4" if pi else "0"), 0, 50,
                      "BGP_MAX_COLLECTORS")
    wandio_options = os.environ.get("LIBTRACEIO", "buffers=2" if pi else None)
    runner = Runner(path, executable or os.environ.get("BGPREADER", "bgpreader"), cap, wandio_options)
    decode_communities = create_decoder(path.parent)

    app = Flask(__name__)
    app.config.update(TRUSTED_HOSTS=["127.0.0.1", "localhost", "192.168.250.1", "192.168.250.84"], MAX_CONTENT_LENGTH=32768)
    app.extensions["bgp_runner"] = runner

    @app.before_request
    def enforce_local_requests():
        if request.method in ("POST", "PUT", "DELETE"):
            origin = request.headers.get("Origin")
            if (origin and origin != request.host_url.rstrip("/")) or not request.is_json:
                abort(403, "Use the local BGP Workbench page to make changes.")

    @app.errorhandler(HTTPException)
    def http_error(error):
        if request.path.startswith("/api/"):
            return jsonify(error=error.description), error.code
        return error

    @app.errorhandler(ValueError)
    def validation_error(error):
        return jsonify(error=str(error)), 400

    @app.get("/")
    def home():
        return render_template("index.html", reader=shutil.which(runner.executable), collector_cap=cap)

    @app.get("/api/library")
    def list_queries():
        with connect(path) as database:
            favorites = database.execute("SELECT * FROM favorites ORDER BY name COLLATE NOCASE")
            runs = database.execute("SELECT * FROM runs ORDER BY rowid DESC LIMIT 100")
            return jsonify(favorites=[decode_query(row) for row in favorites],
                           runs=[decode_query(row) for row in runs])

    @app.post("/api/favorites")
    @app.put("/api/favorites/<int:favorite_id>")
    def save_favorite(favorite_id=None):
        payload = request.get_json()
        if not isinstance(payload, dict):
            raise ValueError("Expected a favorite name and query.")
        name = payload.get("name")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
            raise ValueError("Enter a favorite name of 1–80 characters.")
        name = name.strip()
        query = validate(payload.get("query"))
        values = (name, json.dumps(query), utc_text(utc_now()))
        try:
            with connect(path) as database:
                if favorite_id is None:
                    favorite_id = database.execute(
                        "INSERT INTO favorites (name, query, updated) VALUES (?, ?, ?)", values
                    ).lastrowid
                elif not database.execute("""
                    UPDATE favorites SET name = ?, query = ?, updated = ? WHERE id = ?
                """, (*values, favorite_id)).rowcount:
                    abort(404, "Favorite not found.")
        except sqlite3.IntegrityError:
            return jsonify(error="A favorite with this name already exists."), 409
        return jsonify(id=favorite_id, name=name, query=query)

    @app.delete("/api/favorites/<int:favorite_id>")
    def remove_favorite(favorite_id):
        with connect(path) as database:
            if not database.execute("DELETE FROM favorites WHERE id = ?", (favorite_id,)).rowcount:
                abort(404, "Favorite not found.")
        return jsonify(deleted=True)

    @app.post("/api/runs")
    def new_run():
        payload = request.get_json()
        if not isinstance(payload, dict):
            raise ValueError("Expected query settings.")
        query = validate(payload.get("query"))
        label = payload.get("label", "")
        if not isinstance(label, str) or len(label) > 80:
            raise ValueError("A query label must be at most 80 characters.")
        if query["prefixes"]:
            first, *additional = query["prefixes"].split(", ")
            default_label = f"{first} +{len(additional)}" if additional else first
        elif query["transit"]:
            default_label = f"AS path {query['transit']}"
        elif query["peers"]:
            default_label = f"Peer AS{query['peers'].split(', ')[0]}"
        else:
            default_label = f"RIS Live · {query['collectors']}"
        try:
            run_id = runner.start(query, label.strip() or default_label)
        except FileNotFoundError as error:
            return jsonify(error=str(error)), 503
        except RuntimeError as error:
            return jsonify(error=str(error)), 409
        return jsonify(id=run_id), 202

    def get_run(database, run_id):
        row = database.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            abort(404, "Run not found.")
        return decode_query(row)

    @app.get("/api/runs/<run_id>")
    def get_results(run_id):
        kind = request.args.get("kind", "")
        if kind not in ("", "A", "W", "R"):
            raise ValueError("Choose a supported observation type.")
        bucket = request.args.get("bucket")
        if bucket is not None:
            bucket = bounded_int(bucket, 0, BUCKETS - 1, "Time bucket")
        offset = bounded_int(request.args.get("offset", 0), 0, 100000, "Page offset")
        sort = request.args.get("sort", "time")
        direction = request.args.get("direction", "desc").upper()
        if sort not in SORTS or direction not in ("ASC", "DESC"):
            raise ValueError("Choose a supported sort column and direction.")
        prefix = request.args.get("prefix", "").strip()
        if prefix:
            try:
                if "/" not in prefix:
                    raise ValueError()
                prefix = str(ip_network(prefix, strict=True))
            except ValueError:
                raise ValueError("Filter Prefix with an exact network CIDR, such as 1.1.1.0/24.") from None
        origin = request.args.get("origin", "").strip().upper().removeprefix("AS")
        after = request.args.get("from", "")
        through = request.args.get("through", "")
        filters = {
            "kind": kind, "bucket": bucket, "prefix": prefix or None,
            "origin": bounded_int(origin, 1, 4294967295, "Origin ASN") if origin else None,
            "collector": request.args.get("collector", "").strip() or None,
            "from": parse_utc(after).timestamp() if after else None,
            "through": parse_utc(through).timestamp() + 1 if through else None,
        }
        if after and through and filters["from"] >= filters["through"]:
            raise ValueError("Through UTC must be at or after From UTC.")
        with connect(path) as database:
            database.execute("BEGIN")
            run = get_run(database, run_id)
            results = result_page(database, run, filters, offset, sort, direction, decode_communities)
        return jsonify(run=run, **results)

    @app.post("/api/runs/<run_id>/cancel")
    def cancel_run(run_id):
        if not runner.cancel(run_id):
            with connect(path) as database:
                get_run(database, run_id)
        return jsonify(accepted=True)

    @app.get("/api/runs/<run_id>/results.csv")
    @app.get("/api/runs/<run_id>/prefixes.csv", defaults={"summary": True})
    def export_csv(run_id, summary=False):
        with connect(path) as database:
            run = get_run(database, run_id)
        if run["status"] == "running":
            abort(409, "Wait for the run to finish before exporting.")

        fields = ("utc", *FIELDS, "community_remarks")
        if summary:
            fields = (
                "prefix", "observations", "collector_peer_pairs", "distinct_peer_asns",
                "first_observed_utc", "last_observed_utc",
            )

        command_column = "ris_live_command" if run["query"]["mode"] == "live" else "bgpreader_command"

        @stream_with_context
        def rows_csv():
            buffer = StringIO()
            writer = csv.writer(buffer)
            writer.writerow((*fields, "run_id", "run_status", "query_start_utc", "query_end_utc",
                             "query_settings_json", command_column))
            yield buffer.getvalue()
            query = run["query"]
            metadata = (run_id, run["status"], query["start"], query["end"],
                        json.dumps(query, ensure_ascii=False), run["command"])
            with connect(path) as database:
                rows = prefix_summary(database, run_id) if summary else database.execute("""
                    SELECT timestamp, fields FROM observations WHERE run_id = ? ORDER BY id
                """, (run_id,))
                while batch := rows.fetchmany(500):
                    buffer.seek(0)
                    buffer.truncate()
                    for row in batch:
                        if summary:
                            prefix, count, peers, asns, first_seen, last_seen = row
                            values = (prefix, count, peers, asns, stamp(first_seen), stamp(last_seen))
                        else:
                            item = observation(row, decode_communities)
                            item["community_remarks"] = " | ".join(
                                f"{note['code']} ({note['category']}) {note['remark']} {note['source']}".strip()
                                for note in item["community_notes"]
                            )
                            values = tuple(item[field] for field in fields)
                        writer.writerow([csv_cell(value) for value in (*values, *metadata)])
                    yield buffer.getvalue()

        suffix = "-prefixes" if summary else ""
        return Response(rows_csv(), mimetype="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="bgp-{run_id}{suffix}.csv"'})

    return app


def main():
    parser = argparse.ArgumentParser(description="Run the local BGP Workbench.")
    parser.add_argument("--port", type=int, default=5080)
    options = parser.parse_args()
    state = Path(os.environ.get("BGP_WORKBENCH_DIR", Path(__file__).resolve().parent / "data"))
    state.mkdir(parents=True, exist_ok=True)
    with (state / "app.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.exit(1, "BGP Workbench is already using this data directory.\n")
        app = create_app(state / "workbench.sqlite3")
        try:
            app.run(host="0.0.0.0", port=options.port, debug=False, use_reloader=False)
        finally:
            app.extensions["bgp_runner"].close()


if __name__ == "__main__":
    main()
