"""
Application - Protocol Contracts (Ports)
Interfaces for infrastructure implementations
"""
from datetime import date, datetime
from typing import Protocol, List

from ...domain.entities import DailyActivity, PullRequest, User


class PullRequestProvider(Protocol):
    """Port for fetching pull requests from external source"""
    
    def get_team_members(self) -> List[str]:
        """Fetch all team member logins"""
        ...
    
    def get_user_prs(
        self,
        user_login: str,
        start_date: date,
        end_date: date
    ) -> List[PullRequest]:
        """Fetch pull requests for a user within date range"""
        ...


class CacheRepository(Protocol):
    """Port for caching pull request data"""
    
    def get_cached_prs(
        self,
        user_login: str,
        start_date: date,
        end_date: date
    ) -> List[PullRequest] | None:
        """Retrieve cached PRs, return None if cache miss"""
        ...
    
    def store_prs(
        self,
        user_login: str,
        prs: List[PullRequest],
        fetched_at: datetime
    ) -> None:
        """Store PRs in cache"""
        ...
    
    def should_refresh(self, user_login: str, max_age_hours: int = 24) -> bool:
        """Check if cache should be refreshed"""
        ...


class Reporter(Protocol):
    """Port for generating reports"""
    
    def generate_daily_report(
        self,
        activities: List[DailyActivity],
        report_date: date,
        format: str = "csv"
    ) -> str:
        """Generate report and return file path"""
        ...
    
    def generate_summary(self, activities: List[DailyActivity]) -> dict:
        """Generate summary statistics"""
        ...


class Clock(Protocol):
    """Port for getting current time (enables testing)"""
    
    def now(self) -> datetime:
        """Get current time"""
        ...


class ActivityAnalyzer(Protocol):
    """Port for analyzing PR activity"""
    
    def analyze_daily_activity(
        self,
        user: User,
        prs: List[PullRequest],
        report_date: date
    ) -> DailyActivity:
        """Analyze daily activity for a user"""
        ...
