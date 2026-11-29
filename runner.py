"""Run one local query at a time and persist its output incrementally."""

import json
import math
import os
import re
import selectors
import shlex
import shutil
import signal
import subprocess
import threading
import time
import uuid

from queries import build_command, resolve, utc_now, utc_text
from storage import FIELDS, connect, window


TIMEOUT_SECONDS = 600
PATH_SEGMENTS = re.compile(r"\{[^}]*\}|\[[^\]]*\]|\([^)]*\)|<[^>]*>|\S+")
AS_PATH_INDEX = FIELDS.index("as_path")


def parse_line(line, start, end, transit=()):
    values = line.decode("utf-8", errors="replace").rstrip("\r").split("|")
    if len(values) != len(FIELDS) or values[1] not in ("A", "W", "R"):
        return None
    try:
        timestamp = float(values[2])
    except ValueError:
        return None
    if not math.isfinite(timestamp) or not start <= timestamp < end + 1:
        return None
    if transit:
        path = tuple(PATH_SEGMENTS.findall(values[AS_PATH_INDEX]))
        if not path or not path[-1].isdigit() or path[-1] == transit[0]:
            return None
        if not any(path[i:i + len(transit)] == transit for i in range(len(path) - len(transit) + 1)):
            return None
    return timestamp, values[1], json.dumps(values)


class Runner:
    def __init__(self, database, executable):
        self.database = database
        self.executable = executable
        self.lock = threading.Lock()
        self.active = None

    def start(self, query, label):
        command_path = shutil.which(self.executable)
        if command_path is None:
            raise FileNotFoundError("BGPReader was not found. Check command -v bgpreader or set BGPREADER.")
        fixed = resolve(query)
        args = build_command(command_path, fixed)
        run_id = uuid.uuid4().hex
        stop = threading.Event()
        with self.lock:
            if self.active is not None:
                raise RuntimeError("A query is already running. Cancel it or wait for it to finish.")
            with connect(self.database) as database:
                database.execute("""
                    INSERT INTO runs (id, created, label, query, command, status)
                    VALUES (?, ?, ?, ?, ?, 'running')
                """, (run_id, utc_text(utc_now()), label, json.dumps(fixed), shlex.join(args)))
            worker = threading.Thread(target=self.run, args=(run_id, fixed, args, stop), daemon=True)
            self.active = (run_id, stop, worker)
            worker.start()
        return run_id

    def cancel(self, run_id):
        with self.lock:
            if self.active is None or self.active[0] != run_id:
                return False
            self.active[1].set()
            return True

    def close(self):
        with self.lock:
            if self.active is None:
                return
            _, stop, worker = self.active
            stop.set()
        worker.join()

    def run(self, run_id, query, args, stop):
        try:
            status, message = self.collect(run_id, query, args, stop)
        except Exception as error:
            status, message = "failed", str(error)
        finally:
            with self.lock:
                try:
                    with connect(self.database) as database:
                        database.execute("UPDATE runs SET status = ?, message = ? WHERE id = ?",
                                         (status, message, run_id))
                finally:
                    self.active = None

    def collect(self, run_id, query, args, stop):
        start, end, _ = window(query)
        deadline = time.monotonic() + TIMEOUT_SECONDS
        pending = []
        count = 0
        transit = tuple(query.get("transit", "").split())
        stdout = b""
        stderr = b""
        status, message = "completed", ""
        stdbuf = shutil.which("stdbuf")
        command = [stdbuf, "-oL", *args] if stdbuf else args
        with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              start_new_session=True, bufsize=0) as process, selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ, "output")
            selector.register(process.stderr, selectors.EVENT_READ, "error")
            try:
                while selector.get_map() or process.poll() is None:
                    if stop.is_set():
                        status, message = "cancelled", "Query cancelled. Any collected observations are available."
                        break
                    if time.monotonic() >= deadline:
                        status, message = "timed_out", "Stopped after 10 minutes. Try a shorter window or fewer collectors."
                        break
                    for key, _ in selector.select(timeout=0.25):
                        chunk = os.read(key.fd, 65536)
                        if not chunk:
                            selector.unregister(key.fileobj)
                        if key.data == "error":
                            stderr = (stderr + chunk)[-12000:]
                            continue
                        lines = (stdout + chunk).split(b"\n")
                        stdout = lines.pop() if chunk else b""
                        if len(stdout) > 1048576:
                            raise ValueError("BGPReader returned a line longer than 1 MB.")
                        for line in lines:
                            parsed = parse_line(line, start, end, transit)
                            if parsed is None:
                                continue
                            if count == query["max_rows"]:
                                status, message = "limited", "Row limit reached. Results cover only part of the query."
                                break
                            pending.append((run_id, *parsed))
                            count += 1
                        if status == "limited":
                            break
                    if pending:
                        with connect(self.database) as database:
                            database.executemany("""
                                INSERT INTO observations (run_id, timestamp, kind, fields) VALUES (?, ?, ?, ?)
                            """, pending)
                        pending.clear()
                    if status == "limited":
                        break
            finally:
                if process.poll() is None:
                    try:
                        os.killpg(process.pid, signal.SIGTERM)
                        process.wait(timeout=2)
                    except ProcessLookupError:
                        pass
                    except subprocess.TimeoutExpired:
                        try:
                            os.killpg(process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        process.wait()
        details = stderr.decode("utf-8", errors="replace").strip()
        if status == "completed":
            if process.returncode != 0:
                return "failed", f"BGPReader exited with status {process.returncode}.\n{details}".strip()
            if details:
                return "completed", f"BGPReader diagnostics\n{details}"
        return status, message
