"""
Helper utilities for common operations.
"""

from datetime import datetime, timedelta
from utils.logger import setup_logger


logger = setup_logger(__name__)


def format_datetime(dt, format_str='%Y-%m-%d %H:%M:%S'):
    """
    Format a datetime object to string.
    
    Args:
        dt (datetime): Datetime object
        format_str (str): Format string
        
    Returns:
        str: Formatted datetime string
    """
    if not dt:
        return "N/A"
    
    try:
        return dt.strftime(format_str)
    except Exception as e:
        logger.error(f"Error formatting datetime: {e}")
        return str(dt)


def get_hours_since(dt):
    """
    Calculate hours elapsed since a datetime.
    
    Args:
        dt (datetime): Datetime object
        
    Returns:
        float: Hours elapsed, or None if invalid
    """
    if not dt:
        return None
    
    try:
        now = datetime.utcnow()
        delta = now - dt
        return delta.total_seconds() / 3600
    except Exception as e:
        logger.error(f"Error calculating hours: {e}")
        return None


def truncate_text(text, max_length=100, suffix='...'):
    """
    Truncate text to maximum length.
    
    Args:
        text (str): Text to truncate
        max_length (int): Maximum length
        suffix (str): Suffix for truncated text
        
    Returns:
        str: Truncated text
    """
    if not isinstance(text, str):
        return str(text)
    
    if len(text) <= max_length:
        return text
    
    return text[:max_length - len(suffix)] + suffix


def safe_get_dict(d, key, default=None):
    """
    Safely get value from dictionary with default.
    
    Args:
        d (dict): Dictionary
        key (str): Key
        default: Default value if key not found
        
    Returns:
        Value from dictionary or default
    """
    if not isinstance(d, dict):
        return default
    
    return d.get(key, default)