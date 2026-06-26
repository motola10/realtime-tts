"""
Centralized logging configuration for all services.
Provides structured JSON logging with timestamps and log rotation.
"""

import logging
import logging.handlers
import json
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict
import zoneinfo

# Jakarta timezone
JAKARTA_TZ = zoneinfo.ZoneInfo("Asia/Jakarta")


class JakartaFormatter(logging.Formatter):
    """
    Custom formatter that outputs timestamps in Jakarta/WIB timezone.
    """

    def formatTime(self, record, datefmt=None):
        dt = datetime.fromtimestamp(record.created, tz=JAKARTA_TZ)
        if datefmt:
            return dt.strftime(datefmt)
        return dt.strftime("%Y-%m-%d %H:%M:%S")


class StructuredFormatter(logging.Formatter):
    """
    Custom formatter that outputs JSON-structured logs with consistent timestamps.
    """

    def __init__(self, service_name: str):
        super().__init__()
        self.service_name = service_name

    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON with structured fields."""
        # Get timestamp in ISO 8601 format with Jakarta timezone
        timestamp = datetime.fromtimestamp(record.created, tz=JAKARTA_TZ).isoformat()

        # Build base log structure
        log_data: Dict[str, Any] = {
            "timestamp": timestamp,
            "level": record.levelname,
            "service": self.service_name,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # Add extra fields if present
        if hasattr(record, "session_id"):
            log_data["session_id"] = record.session_id

        if hasattr(record, "request_id"):
            log_data["request_id"] = record.request_id

        if hasattr(record, "conversation_count"):
            log_data["conversation_count"] = record.conversation_count

        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_data, ensure_ascii=False)


def setup_logging(
    service_name: str,
    log_level: str = "INFO",
    log_dir: str = "/app/logs",
    console_output: bool = True,
    max_bytes: int = 100 * 1024 * 1024,  # 100MB
    backup_count: int = 0,  # Number of backup files to keep
) -> logging.Logger:
    """
    Configure logging for a service with both file and console output.

    Args:
        service_name: Name of the service (e.g., "gateway", "stt", "llm-agent", "tts")
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_dir: Directory to store log files
        console_output: Whether to also output to console
        max_bytes: Maximum size of log file before rotation
        backup_count: Number of backup files to keep

    Returns:
        Configured logger instance
    """
    # Create logs directory if it doesn't exist
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    # Get root logger
    logger = logging.getLogger()
    logger.setLevel(getattr(logging, log_level.upper()))

    # Remove existing handlers to avoid duplicates
    logger.handlers.clear()

    # Create JSON formatter
    json_formatter = StructuredFormatter(service_name)

    # Create simple formatter for console (respects Jakarta timezone)
    console_formatter = JakartaFormatter(
        fmt='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # File handler with rotation
    log_file = log_path / f"{service_name}.log"
    file_handler = logging.handlers.RotatingFileHandler(
        filename=log_file,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding='utf-8'
    )
    file_handler.setLevel(getattr(logging, log_level.upper()))
    file_handler.setFormatter(json_formatter)
    logger.addHandler(file_handler)

    # Console handler (if enabled)
    if console_output:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(getattr(logging, log_level.upper()))
        console_handler.setFormatter(console_formatter)
        logger.addHandler(console_handler)

    # Log startup message
    logger.info(
        f"Logging configured for {service_name}",
        extra={
            "log_file": str(log_file),
            "log_level": log_level,
            "max_bytes": max_bytes,
            "backup_count": backup_count,
        }
    )

    return logger


class LogContext:
    """
    Context manager for adding extra fields to logs within a scope.

    Example:
        with LogContext(logger, session_id="abc123", request_id="req_001"):
            logger.info("Processing request")
            # This log will include session_id and request_id
    """

    def __init__(self, logger: logging.Logger, **kwargs):
        self.logger = logger
        self.extra = kwargs
        self._old_factory = None

    def __enter__(self):
        old_factory = logging.getLogRecordFactory()

        def record_factory(*args, **kwargs):
            record = old_factory(*args, **kwargs)
            for key, value in self.extra.items():
                setattr(record, key, value)
            return record

        logging.setLogRecordFactory(record_factory)
        self._old_factory = old_factory
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self._old_factory:
            logging.setLogRecordFactory(self._old_factory)


def add_log_context(**kwargs):
    """
    Decorator to add context to all logs within a function.

    Example:
        @add_log_context(session_id="abc123")
        async def process_request():
            logger.info("Processing")  # Will include session_id
    """
    def decorator(func):
        async def async_wrapper(*args, **wrapper_kwargs):
            old_factory = logging.getLogRecordFactory()

            def record_factory(*record_args, **record_kwargs):
                record = old_factory(*record_args, **record_kwargs)
                for key, value in kwargs.items():
                    setattr(record, key, value)
                return record

            logging.setLogRecordFactory(record_factory)
            try:
                return await func(*args, **wrapper_kwargs)
            finally:
                logging.setLogRecordFactory(old_factory)

        def sync_wrapper(*args, **wrapper_kwargs):
            old_factory = logging.getLogRecordFactory()

            def record_factory(*record_args, **record_kwargs):
                record = old_factory(*record_args, **record_kwargs)
                for key, value in kwargs.items():
                    setattr(record, key, value)
                return record

            logging.setLogRecordFactory(record_factory)
            try:
                return func(*args, **wrapper_kwargs)
            finally:
                logging.setLogRecordFactory(old_factory)

        # Return appropriate wrapper based on function type
        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator
