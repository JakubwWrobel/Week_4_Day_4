"""Logging configuration for Agents."""

import logging
from pathlib import Path
from config.settings import settings

LOGS_DIR = settings.logs_dir
LOG_LEVEL = settings.log_level

def get_logger(name: str) -> logging.Logger:
    """Setup a logger with file and console handlers.
    
    Args:
        name: Logger name (najlepiej przekazywać tu __name__)

    Returns:
        Configured logger
    """
    logger = logging.getLogger(name)
    
    if logger.handlers:
        return logger
        
    logger.setLevel(LOG_LEVEL)
    
    logs_path = Path(LOGS_DIR)
    logs_path.mkdir(parents=True, exist_ok=True)
    
    # File handler - KRYTYCZNE: Wszystkie logi w jednym pliku agent.log
    fh = logging.FileHandler(logs_path / "agent.log", encoding="utf-8")
    fh.setLevel(LOG_LEVEL)
    
    ch = logging.StreamHandler()
    ch.setLevel(LOG_LEVEL)
    
    formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    fh.setFormatter(formatter)
    ch.setFormatter(formatter)
    
    logger.addHandler(fh)
    logger.addHandler(ch)
    
    return logger

# Default logger instance for simple imports (as used in agent.py and memory.py)
logger = get_logger("agent")