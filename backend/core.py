"""Pure logic. Units: W/m2, degC, V, A, W, Wh."""
import math, random
from datetime import timedelta, timezone
IST = timezone(timedelta(hours=5, minutes=30))

WEATHER = {"sunny": 1.0, "cloudy": 0.5, "rainy": 0.2}

def simulate(hour, weather="sunny", capacity_w=1000, ambient=30, rng=random):
    sun = max(0.0, math.sin(math.pi * (hour - 6) / 12)) if 6 < hour < 18 else 0.0
    g = max(0.0, 1000 * sun * WEATHER[weather] * (1 + rng.uniform(-.03, .03)))
    temp = ambient + g * 0.03  # simplified NOCT model
    p = capacity_w * g / 1000 * max(0, 1 - 0.004 * (temp - 25))
    v = 36 - 0.12 * (temp - 25) if g > 0 else 0.0
    return {"irradiance": round(g, 1), "panel_temp": round(temp, 1),
            "voltage": round(v, 2), "current": round(p / v, 3) if v else 0.0}

def power(v, i):
    if any(not isinstance(x, (int, float)) or not math.isfinite(x) or x < 0 for x in (v, i)):
        return None
    return round(v * i, 2)

def energy_wh(rows, max_gap_s=3600):
    """Trapezoidal integral of power; duplicates and long gaps add nothing."""
    total, prev = 0.0, None
    for r in sorted((r for r in rows if r.get("power") is not None), key=lambda r: r["ts"]):
        if prev:
            dt = (r["ts"] - prev["ts"]).total_seconds()
            if 0 < dt <= max_gap_s:
                total += (r["power"] + prev["power"]) / 2 * dt / 3600
        prev = r
    return round(total, 2)

def faults(r, prev=None, capacity_w=1000, max_temp=65):
    out = []
    if r.get("power") is None:
        return [("missing_data", "high", "Voltage or current is missing or invalid")]
    g = r["irradiance"]
    if g > 200 and r["voltage"] < 28: out.append(("low_voltage", "medium", "Voltage below 28 V in good light"))
    if r["current"] > capacity_w / 30 * 1.2: out.append(("overcurrent", "high", "Current above safe limit"))
    if r["panel_temp"] > max_temp: out.append(("high_temperature", "high", f"Panel above {max_temp} degC"))
    if prev and (prev.get("power") or 0) > capacity_w * .2 and r["power"] < prev["power"] * .5:
        out.append(("power_drop", "medium", "Power fell by more than half: cloud or fault"))
    if 10 <= r["ts"].astimezone(IST).hour < 14 and g < 250: out.append(("low_irradiance", "low", "Weak sunlight around midday"))
    if r["voltage"] > 60: out.append(("abnormal_reading", "high", "Voltage outside the panel range"))
    return out

def daily_energy(rows):
    days = {}
    for r in rows:
        days.setdefault(r["ts"].astimezone(IST).date().isoformat(), []).append(r)
    return {d: energy_wh(v) for d, v in sorted(days.items())}
