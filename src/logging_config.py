import logging

from src.config import LoggingSettings


def configure_logging() -> None:
    """Provide timestamped stderr logs when the host has no logging setup."""
    app = logging.getLogger("src")
    app.setLevel(LoggingSettings().log_level)
    if app.hasHandlers():
        return
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    app.addHandler(handler)
