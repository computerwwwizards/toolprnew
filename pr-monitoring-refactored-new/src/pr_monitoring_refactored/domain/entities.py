"""
Domain - Business Entities and Value Objects
Core business logic with no external dependencies
"""
from dataclasses import dataclass
from datetime import datetime, time, date
from enum import Enum
from typing import List
import pytz


class ActivityState(Enum):
    """PR activity classification"""
    IN_WORKING_HOURS = "in_working_hours"
    OUTSIDE_WORKING_HOURS = "outside_working_hours"


@dataclass(frozen=True)
class User:
    """Team member entity"""
    login: str
    
    def __post_init__(self):
        if not self.login:
            raise ValueError("User login cannot be empty")


@dataclass(frozen=True)
class WorkingHours:
    """Working hours configuration value object"""
    start_time: time
    end_time: time
    timezone: str
    
    def __post_init__(self):
        # Validate timezone
        try:
            pytz.timezone(self.timezone)
        except pytz.UnknownTimeZoneError:
            raise ValueError(f"Invalid timezone: {self.timezone}")
        
        # Validate times
        if self.start_time >= self.end_time:
            raise ValueError("Start time must be before end time")
    
    def contains(self, dt: datetime) -> bool:
        """Check if datetime falls within working hours"""
        local_time = dt.time()
        return self.start_time <= local_time < self.end_time


@dataclass(frozen=True)
class PullRequest:
    """Pull request entity"""
    id: str
    repository: str
    title: str
    author: str
    created_at_utc: datetime
    created_at_local: datetime
    is_in_working_hours: bool
    
    def __post_init__(self):
        if not self.id:
            raise ValueError("PR id cannot be empty")
        if not self.repository:
            raise ValueError("PR repository cannot be empty")
        if not self.author:
            raise ValueError("PR author cannot be empty")


@dataclass(frozen=True)
class DailyActivity:
    """User's daily PR activity summary"""
    user: User
    date: date
    pull_requests: List[PullRequest]
    total_prs: int
    prs_in_working_hours: int
    prs_outside_working_hours: int
    
    def __post_init__(self):
        # Validate counts
        expected_total = self.prs_in_working_hours + self.prs_outside_working_hours
        if self.total_prs != expected_total:
            raise ValueError(
                f"Total PRs ({self.total_prs}) doesn't match "
                f"sum of in/out hours ({expected_total})"
            )
        
        if self.total_prs != len(self.pull_requests):
            raise ValueError(
                f"Total PRs ({self.total_prs}) doesn't match "
                f"pull_requests length ({len(self.pull_requests)})"
            )
