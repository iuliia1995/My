"""
Бизнес-логика приложения «Анализ закупок магнитов» (v2).
"""
from __future__ import annotations
import re
from typing import Any


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", str(s).strip().lower().replace("ё", "е"))


def parse_number(v: Any) -> float:
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(" ", "").replace("\u00a0", "").replace(",", ".")
    if s == "":
        return 0.0
    if not re.fullmatch(r"-?\d+(\.\d+)?", s):
        return float("nan")
    return float(s)


# ---------- Парсинг колонок анализа закупки ----------

def parse_columns(names_ms: str, names_ip: str, r_ms: str, r_ip: str,
                  s_ms: str, s_ip: str) -> list[dict]:
    """
    Принимает 6 текстовых блоков: номенклатура МС, номенклатура ИП,
    расход МС, расход ИП, остаток МС, остаток ИП.
    Если names_ip пуст — считаем, что ИП-номенклатура = МС-номенклатура.
    Пустые ячейки в числах = 0.
    """
    def split_col(text: str) -> list[str]:
        return [l.strip() for l in text.replace("\r", "").split("\n")]

    def trim_tail(lst: list[str]) -> list[str]:
        while lst and lst[-1] == "":
            lst.pop()
        return lst

    cols = [trim_tail(split_col(x)) for x in (names_ms, names_ip, r_ms, r_ip, s_ms, s_ip)]

    n = len(cols[0])
    if n == 0:
        raise ValueError("Столбец «Номенклатура МС» пуст — вставьте данные из 1С.")

    names_ip_col = cols[1]
    if not names_ip_col:
        names_ip_col = cols[0]  # если ИП-номенклатура не задана — совпадает с МС

    rows: list[dict] = []
    for i in range(n):
        name_ms = cols[0][i]
        if not name_ms:
            continue
        name_ip = names_ip_col[i] if i < len(names_ip_col) else name_ms

        def get_num(col_idx: int) -> float:
            col = cols[col_idx]
            if i >= len(col):
                return 0.0
            val = parse_number(col[i])
            if val != val:  # NaN
                return 0.0
            return val

        rows.append({
            "name": name_ms,
            "name_ip": name_ip,
            "rMS": get_num(2),
            "rIP": get_num(3),
            "sMS": get_num(4),
            "sIP": get_num(5),
            "ordered": "",
        })
    return rows


# ---------- Статусы ----------

def _parse_ordered_flag(value: Any) -> bool | None:
    if value is None:
        return None
    s = str(value).strip().lower()
    if s == "":
        return None
    if s in {"да", "yes", "y", "+", "1", "true", "истина"}:
        return True
    if s in {"нет", "no", "n", "-", "0", "false", "ложь"}:
        return False
    return None


def status_for(total_stock: float, need: float, ordered: str = "") -> dict:
    flag = _parse_ordered_flag(ordered)

    if flag is True:
        return {"label": "Не требуется", "cls": "green", "qty": 0}
    if flag is False:
        if total_stock < 1000:
            qty = max(0, 1000 - total_stock)
        elif total_stock < 5000 and need > 3000:
            qty = max(0, need - total_stock)
        else:
            qty = max(0, need - total_stock) if need > total_stock else 0
        return {"label": "Заказать", "cls": "red", "qty": qty}

    if total_stock < 1000:
        return {"label": "Заказать", "cls": "red",
                "qty": max(0, 1000 - total_stock)}
    if total_stock < 5000 and need > 3000:
        return {"label": "Планировать закупку", "cls": "yellow",
                "qty": max(0, need - total_stock)}
    return {"label": "Не требуется", "cls": "green", "qty": 0}


def analyze(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        st = status_for(r["sMS"] + r["sIP"], r["rMS"] + r["rIP"], r.get("ordered", ""))
        out.append({**r, "status": st})
    return out


# ---------- Парсинг потребности контрагента (по вставленной таблице) ----------

def parse_counterparty_orders(text: str) -> list[dict]:
    """
    Разбирает вставленную таблицу заказов контрагента.
    Ожидаемый формат (как на скриншоте):
      Контрагент | кол-во
      Заказ № ... тест | Общее кол-во 50
        номенклатура в заказе | 30
        номенклатура в заказе | 20
      Заказ № ... тест 2 | Общее кол-во 60
        номенклатура в заказе | 60

    Возвращает список заказов:
      [{"order": "Заказ № ... тест", "total": 50,
        "items": [{"name": "номенклатура в заказе", "qty": 30}, ...]}, ...]
    """
    lines = [l.rstrip() for l in text.replace("\r", "").split("\n")]
    orders: list[dict] = []
    current: dict | None = None

    order_re = re.compile(r"^\s*Заказ\s*№", re.IGNORECASE)
    total_re = re.compile(r"Общее\s+кол-?во\s*[:=]?\s*(\d+)", re.IGNORECASE)
    num_re = re.compile(r"(\d[\d\s\u00a0]*)$")

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        # пропускаем строку-шапку
        if line.lower().startswith("контрагент") or line.lower().startswith("кол-во"):
            continue

        if order_re.match(line):
            current = {"order": line, "total": 0, "items": []}
            orders.append(current)
            m = total_re.search(line)
            if m:
                current["total"] = int(m.group(1).replace(" ", ""))
            continue

        if current is not None:
            m = num_re.search(line)
            qty = int(m.group(1).replace(" ", "")) if m else 0
            name = line[:m.start()].strip() if m else line
            if name:
                current["items"].append({"name": name, "qty": qty})
    return orders


# ---------- Потребность контрагентов (агрегация) ----------

def aggregate_counterparties(blocks: list[dict]) -> tuple[list[dict], list[str]]:
    """
    blocks: [{"name": str, "orders_text": str, "need": str|number}, ...]
    Возвращает (items, errors). items — список {name, need} (агрегировано по номенклатуре).
    """
    errors: list[str] = []
    agg: dict[str, dict] = {}

    if not blocks:
        errors.append("Добавьте хотя бы одного контрагента.")
        return [], errors

    for bi, b in enumerate(blocks, start=1):
        cname = str(b.get("name", "")).strip()
        need_raw = b.get("need", "")
        orders_text = str(b.get("orders_text", "") or "")
        who = f"«{cname}»" if cname else f"Блок №{bi}"

        if not cname:
            errors.append(f"Блок №{bi}: не указано название контрагента.")

        orders = parse_counterparty_orders(orders_text) if orders_text.strip() else []
        noms = []
        for o in orders:
            for it in o["items"]:
                noms.append(it["name"])

        need = parse_number(need_raw)
        if str(need_raw).strip() == "" and orders:
            # если «потребность» не введена — берём сумму по заказам
            need = sum(it["qty"] for o in orders for it in o["items"])
        elif need != need:
            errors.append(f"{who}: потребность должна быть заполнена числом.")

        if not noms:
            errors.append(f"{who}: не указана ни одна номенклатура в заказах.")

        if not cname or need != need or not noms:
            continue

        for n in noms:
            key = norm(n)
            if key not in agg:
                agg[key] = {"name": n, "need": 0.0}
            agg[key]["need"] += need

    items = sorted(agg.values(), key=lambda x: x["name"].lower())
    return items, errors


def calc_counter(blocks: list[dict], analysis_rows: list[dict]) -> dict:
    items, errors = aggregate_counterparties(blocks)
    warnings: list[str] = []

    if not analysis_rows:
        warnings.append(
            "Данные анализа закупки не сформированы — факт остатки приняты за 0."
        )

    stock_map = {norm(r["name"]): r["sMS"] + r["sIP"] for r in analysis_rows}
    unknown: list[str] = []

    result_items = []
    for v in items:
        key = norm(v["name"])
        has = key in stock_map
        stock = stock_map.get(key, 0.0)
        if not has:
            unknown.append(v["name"])
        result_items.append({
            "name": v["name"],
            "stock": stock,
            "has_stock": has,
            "need": v["need"],
            "rec": max(0.0, v["need"] - stock),
        })

    if unknown:
        warnings.append(
            "Нет в анализе закупки (остаток принят за 0): "
            + ", ".join(unknown) + "."
        )
    return {"items": result_items, "warnings": warnings, "errors": errors}