"""
Infrastructure - Real Clock Implementation
"""
from datetime import datetime
import pytz


class RealClock:
    """Real system clock"""
    
    def __init__(self, timezone: str = "America/Lima"):
        self.timezone = pytz.timezone(timezone)
    
    def now(self) -> datetime:
        """Get current time in configured timezone"""
        return datetime.now(self.timezone)
    
    def utc_now(self) -> datetime:
        """Get current time in UTC"""
        return datetime.now(pytz.UTC)
