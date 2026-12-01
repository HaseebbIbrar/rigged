"""
core/stats.py
Tiny JSON-backed persistent stats table for Rigged -- no database, just a
file next to the game so best-per-level results and the best full run
survive between launches. Safe to delete; it just starts fresh.
"""
import json
import os

_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "stats.json")


def load():
    if os.path.exists(_PATH):
        try:
            with open(_PATH, "r") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save(data):
    try:
        with open(_PATH, "w") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass


def record_level_clear(level_key, deaths, time_seconds):
    """Update the stored best result for a level (fewest deaths, then
    fastest time, as tiebreak). Returns (is_new_best, best_dict)."""
    data = load()
    levels = data.setdefault("levels", {})
    prev = levels.get(level_key)
    candidate = {"deaths": deaths, "time": round(time_seconds, 1)}
    is_new = (prev is None or
              candidate["deaths"] < prev["deaths"] or
              (candidate["deaths"] == prev["deaths"] and candidate["time"] < prev["time"]))
    if is_new:
        levels[level_key] = candidate
        save(data)
        return True, candidate
    return False, prev


def best_level(level_key):
    return load().get("levels", {}).get(level_key)


def record_full_clear(total_deaths, total_time):
    data = load()
    prev = data.get("best_full_clear")
    candidate = {"deaths": total_deaths, "time": round(total_time, 1)}
    is_new = (prev is None or
              candidate["deaths"] < prev["deaths"] or
              (candidate["deaths"] == prev["deaths"] and candidate["time"] < prev["time"]))
    if is_new:
        data["best_full_clear"] = candidate
        save(data)
        return True, candidate
    return False, prev


def best_full_clear():
    return load().get("best_full_clear")
