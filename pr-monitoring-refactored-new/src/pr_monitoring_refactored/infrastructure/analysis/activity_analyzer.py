"""
Infrastructure - Activity Analyzer Implementation
"""
import logging
from datetime import date

from ...domain.entities import DailyActivity, PullRequest, User, WorkingHours


logger = logging.getLogger(__name__)


class SimpleActivityAnalyzer:
    """Analyze pull request activity"""
    
    def __init__(self, working_hours: WorkingHours):
        self.working_hours = working_hours
    
    def analyze_daily_activity(
        self,
        user: User,
        prs: list[PullRequest],
        report_date: date
    ) -> DailyActivity:
        """
        Analyze user's daily PR activity
        
        Args:
            user: User entity
            prs: List of pull requests
            report_date: Date to analyze
        
        Returns:
            Daily activity summary
        """
        # Filter PRs for the specific date
        daily_prs = [
            pr for pr in prs
            if pr.created_at_local.date() == report_date
        ]
        
        # Count PRs in/out of working hours
        prs_in_hours = sum(1 for pr in daily_prs if pr.is_in_working_hours)
        prs_out_hours = len(daily_prs) - prs_in_hours
        
        activity = DailyActivity(
            user=user,
            date=report_date,
            pull_requests=daily_prs,
            total_prs=len(daily_prs),
            prs_in_working_hours=prs_in_hours,
            prs_outside_working_hours=prs_out_hours
        )
        
        logger.debug(
            f"Analyzed activity for {user.login}: "
            f"{activity.total_prs} PRs "
            f"({activity.prs_in_working_hours} in hours, "
            f"{activity.prs_outside_working_hours} out)"
        )
        
        return activity
