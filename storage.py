"""
Хранение данных приложения в JSON-файле рядом с exe/скриптом (v2).
"""
from __future__ import annotations
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any


APP_NAME = "magnet_app"
DEFAULT_STATE: dict[str, Any] = {
    "version": 2,
    "analysis": {},          # period_id -> {"rows": [...], "saved_at": ISO}
    "counterparties": [],    # список блоков (как в UI)
    "history": [],           # [{period_id, counterparty, nomenclature, qty, date}]
    "last_quarter": "1",
}


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def data_file() -> Path:
    return _base_dir() / f"{APP_NAME}_data.json"


def load_state() -> dict[str, Any]:
    path = data_file()
    if not path.exists():
        return json.loads(json.dumps(DEFAULT_STATE))
    try:
        with path.open("r", encoding="utf-8") as f:
            state = json.load(f)
        if not isinstance(state, dict):
            return json.loads(json.dumps(DEFAULT_STATE))
        for k, v in DEFAULT_STATE.items():
            state.setdefault(k, json.loads(json.dumps(v)))
        return state
    except Exception:
        try:
            path.replace(path.with_suffix(".json.broken"))
        except Exception:
            pass
        return json.loads(json.dumps(DEFAULT_STATE))


def save_state(state: dict[str, Any]) -> None:
    path = data_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp_", suffix=".json", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def save_analysis(quarter: str, rows: list[dict]) -> None:
    state = load_state()
    state.setdefault("analysis", {})[quarter] = {
        "rows": rows,
        "saved_at": datetime.now().isoformat(timespec="seconds"),
    }
    state["last_quarter"] = quarter
    save_state(state)


def get_analysis(quarter: str) -> list[dict] | None:
    state = load_state()
    item = (state.get("analysis") or {}).get(quarter)
    if not item:
        return None
    rows = item.get("rows")
    return rows if isinstance(rows, list) else None


def save_counterparties(blocks: list[dict]) -> None:
    state = load_state()
    state["counterparties"] = blocks
    save_state(state)


def get_counterparties() -> list[dict]:
    state = load_state()
    v = state.get("counterparties")
    return v if isinstance(v, list) else []


def get_last_quarter() -> str:
    state = load_state()
    return str(state.get("last_quarter") or DEFAULT_STATE["last_quarter"])


# ---------- История и сброс ----------

def add_history(period_id: str, counterparty: str, nomenclature: str, qty: float) -> None:
    state = load_state()
    state.setdefault("history", []).append({
        "period_id": period_id,
        "counterparty": counterparty,
        "nomenclature": nomenclature,
        "qty": qty,
        "date": datetime.now().isoformat(timespec="seconds"),
    })
    save_state(state)


def get_history() -> list[dict]:
    state = load_state()
    v = state.get("history")
    return v if isinstance(v, list) else []


def reset_all() -> None:
    """Полный сброс базы: удаляем magnet_app_data.json."""
    path = data_file()
    if path.exists():
        path.unlink()