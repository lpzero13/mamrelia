"""Loopback-only desktop launcher. Use --demo for a separate, disposable workspace."""

import argparse
import http.client
import os
import sys
import threading
import webbrowser
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int)
    parser.add_argument("--backup", action="store_true")
    parser.add_argument("--restore", nargs=3, metavar=("DATEI", "SCHLÜSSEL", "NEUER_ORDNER"))
    options = parser.parse_args()
    os.environ["DJANGO_SETTINGS_MODULE"] = "mamrelia.settings"
    os.environ["MAMRELIA_DEMO"] = "1" if options.demo else "0"
    import django

    django.setup()
    from django.conf import settings
    from django.contrib.auth.models import User
    from django.core.management import call_command
    from django.core.wsgi import get_wsgi_application
    from django.db import close_old_connections
    from waitress import create_server

    from ledger import backup
    from ledger.demo import seed

    try:
        if options.restore:
            backup.restore(*options.restore)
            print(
                "Wiederherstellung geprüft. Zum Öffnen MAMRELIA_HOME auf den neuen Ordner setzen."
            )
            return
        if options.backup:
            if not Path(settings.DATABASES["default"]["NAME"]).exists():
                sys.exit("Noch keine Datenbank.")
            print(backup.create())
            return
    except backup.FAILURES as exc:
        sys.exit("Abbruch. " + backup.message(exc))
    host = os.environ.get("MAMRELIA_HOST", "127.0.0.1").strip() or "127.0.0.1"
    port = options.port or (8742 if options.demo else 8741)
    url = f"http://{host if host != '0.0.0.0' else '127.0.0.1'}:{port}/"
    try:
        server = create_server(
            get_wsgi_application(),
            host=host,
            port=port,
            threads=4,
            max_request_body_size=13 * 1024 * 1024,
            expose_tracebacks=False,
            ident="Mamrelia",
        )
    except OSError:
        # A second double-click reopens this installation without running migrations twice.
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
        try:
            connection.request("HEAD", "/static/icons/flower-2.svg")
            response = connection.getresponse()
            running = response.headers.get("Server") == "Mamrelia" and response.status == 200
        except (OSError, http.client.HTTPException):
            running = False
        finally:
            connection.close()
        if running and not options.no_browser:
            webbrowser.open(url)
            return
        sys.exit(f"Port {port} ist belegt. Falls Mamrelia bereits läuft, öffne {url}")
    call_command("migrate", interactive=False, verbosity=0)
    call_command("clearsessions", verbosity=0)
    if options.demo:
        seed()
    stop = threading.Event()

    def periodic():
        while not stop.is_set():
            try:
                if User.objects.exists() and backup.status()["stale"]:
                    backup.create()
            except backup.FAILURES:
                print(
                    "Automatische Sicherung fehlgeschlagen. Bitte Ziel und Schlüssel prüfen.",
                    flush=True,
                )
            finally:
                close_old_connections()
            stop.wait(600)

    threading.Thread(target=periodic, daemon=True).start()
    print(
        "Mamrelia",
        "Demo" if options.demo else "",
        url,
        "\nDatenordner",
        settings.HOME,
        "\nZum Beenden Strg+C drücken.",
        flush=True,
    )
    if not options.no_browser:
        webbrowser.open(url)
    try:
        server.run()
    finally:
        stop.set()


if __name__ == "__main__":
    main()
