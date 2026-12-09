import logging

# HTTP/SDK libraries log full requests and responses at DEBUG (document text, headers).
# Keep them quiet even when the app itself runs in debug mode.
_NOISY_LOGGERS = ("httpx", "httpcore", "openai", "urllib3", "multipart")


def configure_logging(debug: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if debug else logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    for name in _NOISY_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
