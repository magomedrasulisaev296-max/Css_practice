"""Простое веб-приложение, которое на любой GET-запрос возвращает страницу «Контакты»."""

import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE_DIR = Path(__file__).resolve().parent
CONTACTS_FILE = BASE_DIR / "contacts.html"
ERROR_404_FILE = BASE_DIR / "404.html"
ERROR_500_FILE = BASE_DIR / "500.html"

HOST = "127.0.0.1"
PORT = 8000

# Расширения, которые браузер запрашивает как файлы, а не как страницы.
# Если такого файла нет, отдаём страницу 404.
STATIC_EXTENSIONS = {".css", ".js", ".ico", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".woff", ".woff2"}


class ContactServer(BaseHTTPRequestHandler):
    """Обработчик запросов: GET — страница «Контакты», POST — вывод данных в консоль."""

    def do_GET(self):
        try:
            path = urlparse(self.path).path

            # У страницы «Контакты» есть только один локальный файл — общий style.css.
            # Его нужно отдать и по обычному адресу /css/style.css, и при открытии
            # страницы по любому вложенному пути (например, /some/page → /some/page/css/style.css).
            if path.endswith("/css/style.css"):
                self._serve_file(BASE_DIR / "css" / "style.css", "text/css; charset=utf-8")
            elif Path(path).suffix.lower() in STATIC_EXTENSIONS:
                # Запрос отсутствующего файла (например, /favicon.ico) — это 404.
                self._send_error_page(404, ERROR_404_FILE)
            else:
                # Любой обычный GET-запрос возвращает страницу «Контакты».
                self._send_page(CONTACTS_FILE)
        except Exception as error:  # noqa: BLE001 — последний рубеж, чтобы сервер не падал
            self._handle_internal_error(error)

    def do_POST(self):
        try:
            length_header = self.headers.get("Content-Length", "0")
            try:
                length = int(length_header)
            except ValueError:
                length = 0

            raw_data = self.rfile.read(length).decode("utf-8", errors="replace") if length > 0 else ""
            self._print_post_data(raw_data)

            # После POST просто показываем ту же страницу «Контакты».
            self._send_page(CONTACTS_FILE)
        except Exception as error:  # noqa: BLE001
            self._handle_internal_error(error)

    def _send_page(self, file_path: Path):
        """Прочитать HTML-файл через контекстный менеджер и отправить его клиенту."""
        try:
            with open(file_path, "r", encoding="utf-8") as file:
                html = file.read()
        except OSError as error:
            self._handle_internal_error(error)
            return

        self._send_html(200, html)

    def _serve_file(self, file_path: Path, content_type: str):
        """Отдать статический файл (используется для css/style.css)."""
        try:
            with open(file_path, "rb") as file:
                content = file.read()
        except OSError as error:
            self._handle_internal_error(error)
            return

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def _send_error_page(self, status: int, file_path: Path):
        """Отправить HTML-страницу ошибки (404.html или 500.html)."""
        try:
            with open(file_path, "r", encoding="utf-8") as file:
                html = file.read()
        except OSError:
            # Если файл со страницей ошибки тоже недоступен, отдаём простой HTML.
            html = (
                "<!DOCTYPE html><html lang='ru'><head><meta charset='utf-8'>"
                f"<title>Ошибка {status}</title></head>"
                f"<body><h1>Ошибка {status}</h1><p><a href='/'>На главную</a></p></body></html>"
            )

        self._send_html(status, html)

    def _send_html(self, status: int, html: str):
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _handle_internal_error(self, error: Exception):
        print(f"Ошибка при обработке запроса {self.path}: {error}")
        self._send_error_page(500, ERROR_500_FILE)

    def _print_post_data(self, raw_data: str):
        """Вывести в консоль все данные, которые пользователь отправил через POST."""
        print()
        print("=" * 60)
        print("POST-запрос: получены данные от пользователя")
        print(f"Путь: {self.path}")
        print(f"Content-Type: {self.headers.get('Content-Type', 'не указан')}")
        print(f"Сырые данные: {raw_data!r}")

        # Обычная HTML-форма отправляет данные в формате application/x-www-form-urlencoded.
        fields = parse_qs(raw_data, keep_blank_values=True)
        if fields and "=" in raw_data:
            print("Поля формы:")
            for name, values in fields.items():
                for value in values:
                    print(f"  {name}: {value}")
        elif raw_data:
            # Если вдруг пришёл JSON — тоже покажем его красиво.
            try:
                data = json.loads(raw_data)
            except json.JSONDecodeError:
                print("Не удалось разобрать тело запроса ни как форму, ни как JSON.")
            else:
                print("JSON:")
                print(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            print("Тело запроса пустое — пользователь ничего не ввёл.")

        print("=" * 60)
        print()

    def log_message(self, format, *args):
        """Писать журнал запросов в stdout (чтобы он был рядом с данными POST)."""
        print(f"[{self.log_date_time_string()}] {format % args}")


def main():
    # Чтобы русский текст в данных POST не ронял печать в консоли Windows.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    with HTTPServer((HOST, PORT), ContactServer) as server:
        print(f"Сервер запущен: http://{HOST}:{PORT}")
        print("Любой GET-запрос возвращает страницу «Контакты».")
        print("Данные POST-запроса выводятся в эту консоль.")
        print("Для остановки нажмите Ctrl+C.")
        print()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nСервер остановлен.")


if __name__ == "__main__":
    main()
