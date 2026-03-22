"""
Structured logger with colour + optional file output.
"""
import logging
import sys
from config import CFG

def get_logger(name: str = "VRP") -> logging.Logger:
    logger = logging.getLogger(name)
    
    if not logger.handlers:
        level = logging.DEBUG if CFG.DEBUG else logging.INFO
        logger.setLevel(level)

        fmt = logging.Formatter(
            "[%(asctime)s] %(levelname)-8s │ %(name)-14s │ %(message)s",
            datefmt="%H:%M:%S",
        )

        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        logger.addHandler(sh)

    return logger