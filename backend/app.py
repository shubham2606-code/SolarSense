"""SolarSense: self-running solar plant simulator (software only, no hardware)."""
import csv, io, math, os, random, threading, time, uuid
from datetime import datetime, timedelta
from flask import Flask, jsonify, request, Response
from flask_cors import CORS
from pymongo import MongoClient
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score
import core, iot

BUILD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend", "build")
app = Flask(__name__, static_folder=BUILD, static_url_path=""); CORS(app)
STEP = timedelta(minutes=15)
LOCK = threading.RLock()
CFG = {"capacity_w": 1000.0, "ambient": 30.0, "max_temp": 65.0, "weather": "auto", "faults": True, "speed": 1.0, "tariff": 8.0, "battery_wh": 2000.0, "running": True, "device": True}
LIMITS = {"capacity_w": (100, 100000), "ambient": (-20, 55), "max_temp": (30, 100), "speed": (0.2, 10), "tariff": (0, 100), "battery_wh": (100, 100000)}
rows, alerts, S, db = [], [], {}, None

def connect():
    """MongoDB is optional: without it, data stays in memory."""
    global db
    try:
        c = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017/"), serverSelectionTimeoutMS=1500)
        c.admin.command("ping"); db = c[os.getenv("MONGO_DB", "solarsense")]
    except Exception:
        db = None

def save(name, docs):
    if db is None or not docs: return
    try: db[name].insert_many([dict(d) for d in docs])
    except Exception: app.logger.warning("MongoDB write failed")

def step(persist=True):
    """Advance 15 simulated minutes. Weather, temperature and faults are automatic."""
    rng, t = S["rng"], S["clock"]
    hour = t.hour + t.minute / 60
    if t.minute == 0 and t.hour % 3 == 0:
        S["sky"] = rng.choices(list(core.WEATHER), [6, 3, 1])[0]
    sky = S["sky"] if CFG["weather"] == "auto" else CFG["weather"]
    amb = CFG["ambient"] + 4 * math.sin(math.pi * (hour - 9) / 12)
    r = core.simulate(hour, sky, CFG["capacity_w"], amb, rng)
    r.update(ts=t, session=S["id"], source="simulation", weather=sky, ambient=round(amb, 1))
    if CFG["faults"] and r["irradiance"] > 250 and rng.random() < .02:
        kind = rng.choice(["shade", "wiring", "dropout", "heat"])
        if kind == "shade": r["current"] = round(r["current"] * .3, 3)
        if kind == "wiring": r["voltage"] = 24.0
        if kind == "dropout": r["voltage"] = None
        if kind == "heat": r["panel_temp"] = round(CFG["max_temp"] + 4, 1)
    r["power"] = core.power(r["voltage"], r["current"])
    S["clock"] = t + STEP
    if not persist: ingest(r, False)
    elif CFG["device"] and not iot.publish({**r, "ts": t.isoformat()}): ingest(r)

def receive(data):
    with LOCK:
        if data.get("session") != S.get("id"): return
        data["ts"] = datetime.fromisoformat(data["ts"])
        ingest(data)

def ingest(r, persist=True):
    """Backend side: power, battery, fault checks and storage."""
    t = r["ts"]; hour = t.hour + t.minute / 60
    r["power"] = core.power(r["voltage"], r["current"])
    # simulated home load and battery; positive battery = charging, positive grid = import
    load = round(CFG["capacity_w"] * (.45 if 18 <= hour < 23 else .3 if 6 <= hour < 18 else .12))
    size, soc = CFG["battery_wh"], rows[-1]["soc"] if rows else 50.0
    spare = (r["power"] or 0) - load
    batt = min(spare, (100 - soc) / 100 * size * 4) if spare > 0 else max(spare, -max(soc - 20, 0) / 100 * size * 4)
    r.update(load=load, battery=round(batt, 1), grid=round(batt - spare, 1), soc=round(min(100, max(0, soc + batt * .25 / size * 100)), 1))
    found = core.faults(r, rows[-1] if rows else None, CFG["capacity_w"], CFG["max_temp"])
    for a in alerts:
        if a["active"] and t - a["last"] > timedelta(hours=1): a["active"] = False
    for kind, sev, msg in found:
        old = next((a for a in alerts if a["active"] and a["kind"] == kind), None)
        if old: old["last"] = t
        else:
            a = dict(id=uuid.uuid4().hex, session=S["id"], kind=kind, severity=sev, message=msg, ts=t, last=t, active=True, ack=False)
            alerts.append(a)
            if persist: save("alerts", [a])
    rows.append(r)
    del rows[:-60 * 96]; del alerts[:-200]
    if persist: save("sensor_readings", [r])

def reset(days=30):
    with LOCK:
        rows.clear(); alerts.clear()
        now = datetime.now(core.IST).replace(hour=6, minute=0, second=0, microsecond=0)
        S.update(id=uuid.uuid4().hex, rng=random.Random(42), sky="sunny", clock=now - timedelta(days=days), model=None)
        while S["clock"] < now + STEP * 24: step(False)  # open at noon so the screen has data
        save("sensor_readings", rows); save("alerts", alerts)

def run_forever():
    while True:
        time.sleep(1 / CFG["speed"])
        with LOCK:
            if CFG["running"]: step()

def out(d):
    return {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in d.items() if k != "session"}

def selected():
    a, b = request.args.get("from") or "0000", request.args.get("to") or "9999"
    with LOCK: return [r for r in rows if a <= r["ts"].date().isoformat() <= b]

def summarise(d):
    good = [r for r in d if r["power"] is not None]
    sun = [r["power"] for r in good if r["irradiance"] > 0]
    ins = core.energy_wh([{"ts": r["ts"], "power": r["irradiance"]} for r in good])
    return dict(peak_w=max((r["power"] for r in good), default=0), average_daylight_w=round(sum(sun) / len(sun), 1) if sun else 0,
                estimated_performance_ratio=round(100 * core.energy_wh(good) * 1000 / (CFG["capacity_w"] * ins), 1) if ins else None)

@app.get("/")
def home():
    if os.path.exists(os.path.join(BUILD, "index.html")): return app.send_static_file("index.html")
    return "Frontend not built. Run: cd frontend && npm install && npm run build", 404

@app.get("/api/dashboard/overview")
def overview():
    with LOCK:
        d = list(rows); daily = core.daily_energy(d)
        today = d[-1]["ts"].date()
        kwh = sum(daily.values()) / 1000
        health = max(0, 100 - sum({"high": 30, "medium": 15, "low": 5}[a["severity"]] for a in alerts if a["active"]))
        seen = iot.status["last_seen"]
        link = dict(mqtt=iot.server.is_connected(), online=bool(seen and time.time() - seen < max(5, 3 / CFG["speed"])),
                    messages=iot.status["messages"], age=round(time.time() - seen) if seen else None,
                    payload=iot.status["payload"], topic=iot.TOPIC, device=iot.DEVICE, broker=f"{iot.HOST}:{iot.PORT}")
        return jsonify(iot=link, health=health, saved=round(kwh * CFG["tariff"]), co2=round(kwh * .7, 1), latest=out(d[-1]), history=[out(r) for r in d[-96:]], daily=daily, energy_wh=daily[today.isoformat()],
                       summary=summarise(d), settings=CFG, database=db is not None,
                       alerts=[out(a) for a in reversed(alerts[-50:])])

@app.post("/api/settings")
def settings():
    b = request.get_json(silent=True) or {}
    try:
        new = {}
        for k, v in b.items():
            if k in LIMITS:
                v = float(v); lo, hi = LIMITS[k]; assert lo <= v <= hi
            elif k == "weather": assert v == "auto" or v in core.WEATHER
            elif k in ("faults", "running", "device"): assert isinstance(v, bool)
            else: raise ValueError
            new[k] = v
    except (ValueError, TypeError, AssertionError):
        return jsonify(error="That value is out of range"), 400
    with LOCK:
        CFG.update(new)
        if "capacity_w" in new: S["model"] = None
    return jsonify(CFG)

@app.post("/api/simulation/reset")
def restart():
    reset(); return jsonify(ok=True)

@app.post("/api/alerts/<aid>/acknowledge")
def ack(aid):
    with LOCK:
        a = next((a for a in alerts if a["id"] == aid), None)
        if not a: return jsonify(error="Alert not found"), 404
        a["ack"] = True
    if db is not None:
        try: db.alerts.update_one({"id": aid}, {"$set": {"ack": True}})
        except Exception: app.logger.warning("MongoDB write failed")
    return jsonify(ok=True)

@app.get("/api/predictions")
def predict():
    with LOCK:
        d = [r for r in rows if r["irradiance"] > 0 and r["power"] is not None]
        today, cached = rows[-1]["ts"].date(), S.get("model")
    if len(d) < 30: return jsonify(available=False, reason="Needs 30 daylight readings")
    if not cached or cached[0] != today:  # retrain once per simulated day
        X = [[r["irradiance"], r["panel_temp"]] for r in d]; y = [r["power"] for r in d]; cut = int(len(d) * .8)
        m = RandomForestRegressor(n_estimators=40, random_state=0).fit(X[:cut], y[:cut]); p = m.predict(X[cut:])
        cached = (today, dict(available=True, mae_w=round(mean_absolute_error(y[cut:], p), 1), r2=round(r2_score(y[cut:], p), 3),
                              actual=y[cut:][-60:], predicted=[round(float(v), 1) for v in p[-60:]]))
        S["model"] = cached
    return jsonify(cached[1])

@app.get("/api/ping")
def ping(): return jsonify(ok=True)

@app.get("/api/health")
def health(): return jsonify(ok=True, database=db is not None)

@app.get("/api/sensors/latest")
def latest(): return jsonify(out(rows[-1]))

@app.get("/api/sensors/history")
def history(): return jsonify([out(r) for r in selected()])

@app.get("/api/reports/csv")
def report_csv():
    f = io.StringIO()
    w = csv.DictWriter(f, ["ts", "source", "weather", "irradiance", "panel_temp", "voltage", "current", "power"], extrasaction="ignore")
    w.writeheader(); w.writerows(out(r) for r in selected())
    return Response(f.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=simulation.csv"})

@app.get("/api/reports/pdf")
def report_pdf():
    f = io.BytesIO(); st = getSampleStyleSheet()
    table = [["Date (IST)", "Energy (Wh)"]] + [[k, v] for k, v in core.daily_energy(selected()).items()]
    SimpleDocTemplate(f).build([Paragraph("SolarSense AI report", st["Title"]),
        Paragraph("All values are simulated, not physical sensor measurements.", st["Normal"]), Table(table)])
    return Response(f.getvalue(), mimetype="application/pdf", headers={"Content-Disposition": "attachment; filename=report.pdf"})

if __name__ == "__main__":
    connect(); reset()
    iot.start(receive)
    threading.Thread(target=run_forever, daemon=True).start()
    print("SolarSense is running: open http://localhost:5000")
    app.run(port=5000)
