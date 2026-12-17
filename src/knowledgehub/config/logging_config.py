"""Central logging configuration with conservative secret redaction."""
import logging
import logging.config


class SensitiveDataFilter(logging.Filter):
    SENSITIVE_MARKERS = ("api_key", "password", "token", "secret", "authorization")

    def filter(self, record):
        message = record.getMessage()
        if any(marker in message.lower() for marker in self.SENSITIVE_MARKERS):
            record.msg = "[REDACTED: potentially sensitive log message]"
            record.args = ()
        return True


def configure_logging(level: str = "INFO"):
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        force=True,
    )
    sensitive_filter = SensitiveDataFilter()
    root_logger = logging.getLogger()
    root_logger.addFilter(sensitive_filter)
    # Attach the filter to handlers as well, so records propagated from named
    # child loggers are filtered before they reach the console.
    for handler in root_logger.handlers:
        handler.addFilter(sensitive_filter)


def get_logger(name: str):
    return logging.getLogger(name)
