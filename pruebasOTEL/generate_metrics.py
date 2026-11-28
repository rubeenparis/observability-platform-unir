"""Genera tráfico periódico para la aplicación de prueba."""

import argparse
import logging
import math
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import urlopen

REQUESTS = (
    ("/health", 200),
    ("/work?delay_ms=200", 200),
    ("/users/1", 200),
    ("/users/0", 400),
    ("/error", 500),
)


def positive_seconds(value):
    try:
        seconds = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError("indica un número de segundos") from None
    if not math.isfinite(seconds) or seconds <= 0:
        raise argparse.ArgumentTypeError("los segundos deben ser finitos y mayores que cero")
    return seconds


def send_request(base_url, path, expected_status, timeout):
    started = time.monotonic()
    try:
        with urlopen(base_url + path, timeout=timeout) as response:
            status = response.status
    except HTTPError as error:
        status = error.code
        error.close()
    except (URLError, OSError) as error:
        logging.warning("GET %s | %s", path, error)
        return

    elapsed_ms = (time.monotonic() - started) * 1000
    if status == expected_status:
        logging.info("GET %s | HTTP %d | %.0f ms", path, status, elapsed_ms)
    else:
        logging.warning(
            "GET %s | HTTP %d (esperado %d) | %.0f ms",
            path, status, expected_status, elapsed_ms,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--interval", type=positive_seconds, default=5.0,
                        help="segundos entre inicios de rondas (por defecto, 5)")
    parser.add_argument("--timeout", type=positive_seconds, default=2.0,
                        help="tiempo de espera por petición en segundos (por defecto, 2)")
    parser.add_argument("--once", action="store_true", help="ejecuta una sola ronda")
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/")
    try:
        url = urlsplit(base_url)
        url.port  # Valida el puerto, si se especifica.
    except ValueError as error:
        parser.error(f"--base-url: {error}")
    if url.scheme not in ("http", "https") or not url.hostname or url.query or url.fragment:
        parser.error("--base-url debe ser una URL HTTP(S) sin consulta ni fragmento")

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        while True:
            started = time.monotonic()
            for path, status in REQUESTS:
                send_request(base_url, path, status, args.timeout)
            if args.once:
                break
            time.sleep(max(0, args.interval - (time.monotonic() - started)))
    except KeyboardInterrupt:
        logging.info("Generador detenido")


if __name__ == "__main__":
    main()
