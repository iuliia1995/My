"""
Точка входа: открывает нативное окно с нашим UI (ui/index.html).
Запуск в dev-режиме:  python app.py
Запуск из exe:        MagnetApp.exe
"""
from __future__ import annotations
import sys
from pathlib import Path

import webview

from api import get_api


def ui_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "ui"
    return Path(__file__).resolve().parent / "ui"


def main() -> None:
    index = ui_dir() / "index.html"
    if not index.exists():
        raise SystemExit(f"Не найден UI: {index}")

    window = webview.create_window(
        title="Анализ закупок магнитов",
        url=index.as_uri(),
        js_api=get_api(),
        width=1280,
        height=860,
        min_size=(900, 600),
    )

    # Пытаемся открыть на встроенном WebView2 (Edge), при неудаче — mshtml (IE-движок).
    try:
        webview.start(gui="edgechromium", debug=False)
    except Exception as e:
        print(f"WebView2 недоступен, пробуем mshtml: {e}", file=sys.stderr)
        webview.start(gui="mshtml", debug=False)


if __name__ == "__main__":
    main()