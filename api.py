"""
Мост между UI (JS) и логикой Python (v2).
"""
from __future__ import annotations
from typing import Any

import logic
import storage


MONTHS = [
    "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
]

PERIODS = [
    {"id": str(i + 1), "label": f"{MONTHS[i]} – {MONTHS[(i + 2) % 12]}"}
    for i in range(12)
]


class Api:
    # ---------- Анализ закупки ----------

    def get_periods(self) -> list[dict]:
        return PERIODS

    def get_last_period(self) -> str:
        return storage.get_last_quarter()

    def get_period_stub(self, period_id: str) -> dict[str, str]:
        return {
            "names_ms": "", "names_ip": "",
            "r_ms": "", "r_ip": "", "s_ms": "", "s_ip": "",
        }

    def get_saved_analysis(self, period_id: str) -> dict[str, Any]:
        rows = storage.get_analysis(period_id)
        return {"rows": rows}

    def parse_and_analyze_cols(self, names_ms: str, names_ip: str,
                               r_ms: str, r_ip: str, s_ms: str, s_ip: str,
                               period_id: str) -> dict[str, Any]:
        try:
            rows = logic.parse_columns(names_ms, names_ip, r_ms, r_ip, s_ms, s_ip)
        except ValueError as e:
            return {"ok": False, "rows": [], "error": str(e)}
        analyzed = logic.analyze(rows)
        try:
            storage.save_analysis(period_id, rows)
            state = storage.load_state()
            state["last_quarter"] = period_id
            storage.save_state(state)
        except Exception as e:
            return {"ok": True, "rows": analyzed,
                    "error": f"Не удалось сохранить: {e}"}
        return {"ok": True, "rows": analyzed, "error": None}

    def save_ordered(self, period_id: str, index: int, value: str) -> dict[str, Any]:
        rows = storage.get_analysis(period_id) or []
        if 0 <= index < len(rows):
            rows[index]["ordered"] = value
            storage.save_analysis(period_id, rows)
        return {"ok": True}

    def recalculate_status(self, total_stock: float, need: float, ordered: str) -> dict:
        return logic.status_for(total_stock, need, ordered)

    # ---------- Контрагенты ----------

    def get_counterparties(self) -> list[dict]:
        return storage.get_counterparties()

    def save_counterparties(self, blocks: list[dict]) -> dict[str, Any]:
        storage.save_counterparties(blocks)
        return {"ok": True}

    def calc_counter(self, blocks: list[dict], period_id: str) -> dict[str, Any]:
        analysis_rows = storage.get_analysis(period_id) or []
        res = logic.calc_counter(blocks, analysis_rows)
        return {
            "items": res["items"],
            "warnings": res["warnings"],
            "errors": res["errors"],
        }

    def get_history(self) -> list[dict]:
        return storage.get_history()

    def reset_all(self) -> dict[str, Any]:
        storage.reset_all()
        return {"ok": True}


def get_api() -> Api:
    return Api()