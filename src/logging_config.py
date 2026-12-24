import logging


def configure_logging() -> None:
    """Provide timestamped stderr logs when the host has no logging setup."""
    app = logging.getLogger("src")
    if app.hasHandlers():
        return
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    app.addHandler(handler)
    app.setLevel(logging.INFO)
