#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
File-based logger for LINSTOR Datastore driver scripts.

Writes timestamped log entries to a log file so you can verify
whether each script executed, what arguments it received, and
whether it succeeded or failed.

Log file location (first writable path wins):
  1. /var/log/one/linstor_driver_datastore.log
  2. /tmp/linstor_driver_datastore.log

Usage in any datastore script:
    from logger import log
    log.info("message here")
    log.error("something went wrong")
"""

import logging
import logging.handlers
import os
import sys

LOG_PATHS = [
    "/var/log/one/linstor_driver_datastore.log",
    "/tmp/linstor_driver_datastore.log",
]

MAX_LOG_SIZE = 10 * 1024 * 1024  # 10 MB
BACKUP_COUNT = 3


def _get_log_path():
    for path in LOG_PATHS:
        log_dir = os.path.dirname(path)
        if os.path.isdir(log_dir) and os.access(log_dir, os.W_OK):
            return path
    return LOG_PATHS[-1]


def _get_script_name():
    name = os.path.basename(sys.argv[0]) if sys.argv[0] else "unknown"
    return "datastore/{}".format(name)


def setup_logger():
    script_name = _get_script_name()
    logger = logging.getLogger("linstor_datastore_driver")

    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    log_path = _get_log_path()
    try:
        handler = logging.handlers.RotatingFileHandler(
            log_path,
            maxBytes=MAX_LOG_SIZE,
            backupCount=BACKUP_COUNT,
        )
    except (IOError, OSError):
        handler = logging.StreamHandler(sys.stderr)

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)-7s] [{script}] %(message)s".format(script=script_name),
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    return logger


log = setup_logger()
