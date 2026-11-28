"""GameWala attendance bridge agent.

Runs on a PC inside the shop LAN (Windows or Linux). Every N minutes it pulls punch logs from the
fingerprint / face machines (eSSL / ZKTeco protocol, TCP 4370) and pushes them to the GameWala server
over HTTPS with an API key. If the internet is down, punches are kept in a local SQLite queue and sent later.

    python bridge.py                # run forever (use Task Scheduler / NSSM / systemd)
    python bridge.py --once         # one cycle (good for Task Scheduler every 10 min)
    python bridge.py --simulate     # no machine needed – sends fake punches for testing
    python bridge.py --test         # test connection to each device and the server
"""
import argparse
import configparser
import json
import logging
import os
import random
import sqlite3
import sys
import time
from datetime import datetime, timedelta

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
log = logging.getLogger("bridge")


def load_config(path):
    cfg = configparser.ConfigParser()
    if not cfg.read(path):
        sys.exit(f"Config file not found: {path} (copy config.example.ini to config.ini)")
    server = cfg["server"]
    devices = []
    for sec in cfg.sections():
        if sec.startswith("device"):
            d = cfg[sec]
            devices.append({"name": d.get("name", sec), "ip": d.get("ip"), "port": d.getint("port", 4370),
                            "password": d.getint("password", 0), "serial": d.get("serial", "")})
    return {"url": server.get("url").rstrip("/"), "key": server.get("api_key"), "interval": server.getint("interval_minutes", 10),
            "verify_tls": server.getboolean("verify_tls", True), "days_back": server.getint("days_back", 3)}, devices


class Queue:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS q (uid TEXT, ts TEXT, punch TEXT, device TEXT, sent INTEGER DEFAULT 0, "
                        "PRIMARY KEY(uid, ts))")
        self.db.commit()

    def add(self, rows, device):
        n = 0
        for uid, ts, punch in rows:
            try:
                self.db.execute("INSERT INTO q(uid, ts, punch, device) VALUES (?,?,?,?)", (str(uid), ts, str(punch), json.dumps(device)))
                n += 1
            except sqlite3.IntegrityError:
                pass
        self.db.commit()
        return n

    def pending(self, limit=2000):
        return self.db.execute("SELECT uid, ts, punch, device FROM q WHERE sent=0 ORDER BY ts LIMIT ?", (limit,)).fetchall()

    def mark_sent(self, rows):
        self.db.executemany("UPDATE q SET sent=1 WHERE uid=? AND ts=?", [(r[0], r[1]) for r in rows])
        self.db.commit()


def pull(device, days_back):
    from zk import ZK  # pip install pyzk

    zk = ZK(device["ip"], port=device["port"], timeout=15, password=device["password"], ommit_ping=True)
    conn = zk.connect()
    try:
        conn.disable_device()
        logs = conn.get_attendance() or []
    finally:
        try:
            conn.enable_device()
        finally:
            conn.disconnect()
    since = datetime.now() - timedelta(days=days_back)
    return [(a.user_id, a.timestamp.isoformat(), getattr(a, "punch", "")) for a in logs if a.timestamp >= since]


def simulate(device):
    now = datetime.now()
    rows = []
    for uid in range(101, 109):
        t_in = now.replace(hour=10, minute=random.randint(20, 55), second=0, microsecond=0)
        rows.append((uid, t_in.isoformat(), "0"))
        if now.hour >= 20:
            rows.append((uid, now.replace(hour=20, minute=random.randint(25, 59)).isoformat(), "1"))
    return rows


def push(conf, queue):
    rows = queue.pending()
    if not rows:
        return 0
    by_dev = {}
    for r in rows:
        by_dev.setdefault(r[3], []).append(r)
    sent = 0
    for dev_json, items in by_dev.items():
        dev = json.loads(dev_json)
        body = {"device": {"name": dev["name"], "ip": dev["ip"], "serial": dev.get("serial", "")},
                "punches": [{"user_id": u, "timestamp": ts, "punch": p} for u, ts, p, _ in items]}
        r = requests.post(f"{conf['url']}/api/attendance/bridge/push/", json=body, timeout=30, verify=conf["verify_tls"],
                          headers={"X-Bridge-Key": conf["key"]})
        if r.status_code == 200:
            queue.mark_sent(items)
            sent += len(items)
            log.info("pushed %s punches for %s → %s", len(items), dev["name"], r.json())
        else:
            log.warning("server refused (%s): %s", r.status_code, r.text[:200])
    return sent


def cycle(conf, devices, queue, sim=False):
    for d in devices:
        try:
            rows = simulate(d) if sim else pull(d, conf["days_back"])
            new = queue.add(rows, d)
            log.info("%s: read %s, new %s", d["name"], len(rows), new)
        except Exception as e:  # device offline etc.
            log.warning("%s: cannot read device (%s)", d["name"], e)
    try:
        push(conf, queue)
    except requests.RequestException as e:
        log.warning("server not reachable, will retry: %s", e)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=os.path.join(HERE, "config.ini"))
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(os.path.join(HERE, "bridge.log"))])
    conf, devices = load_config(a.config)
    queue = Queue(os.path.join(HERE, "queue.sqlite3"))
    if a.test:
        for d in devices:
            try:
                rows = pull(d, 1)
                print(f"OK  {d['name']} {d['ip']}:{d['port']} – {len(rows)} punches in last day")
            except Exception as e:
                print(f"ERR {d['name']} {d['ip']}:{d['port']} – {e}")
        try:
            r = requests.post(f"{conf['url']}/api/attendance/bridge/push/", json={"punches": []}, timeout=15,
                              verify=conf["verify_tls"], headers={"X-Bridge-Key": conf["key"]})
            print("Server:", r.status_code, r.text[:120])
        except requests.RequestException as e:
            print("Server not reachable:", e)
        return
    while True:
        cycle(conf, devices, queue, a.simulate)
        if a.once:
            break
        time.sleep(conf["interval"] * 60)


if __name__ == "__main__":
    main()
