"""
Application - PR Reporting Use Cases
Business logic orchestration with dependency injection
"""
import logging
from dataclasses import dataclass
from datetime import date
from typing import List
from antidote import injectable, inject

from ..contracts.ports import (
    PullRequestProvider,
    CacheRepository,
    Reporter,
    Clock,
    ActivityAnalyzer
)
from ...domain.entities import DailyActivity, User


logger = logging.getLogger(__name__)


@dataclass
class FetchPRsRequest:
    """Request to fetch PRs for users"""
    user_logins: List[str]
    start_date: date
    end_date: date
    use_cache: bool = True


@dataclass
class FetchPRsResponse:
    """Response with fetched PRs"""
    activities_by_user: dict[str, List[DailyActivity]]


@injectable
class FetchPRsUseCase:
    """Use case: Fetch pull requests with caching logic"""
    
    def __init__(
        self,
        pr_provider: PullRequestProvider,
        cache: CacheRepository,
        analyzer: ActivityAnalyzer,
        clock: Clock
    ):
        self.pr_provider = pr_provider
        self.cache = cache
        self.analyzer = analyzer
        self.clock = clock
    
    def execute(self, request: FetchPRsRequest) -> FetchPRsResponse:
        """
        Fetch PRs for users with intelligent caching
        
        Strategy:
        1. Check cache for each user
        2. If cache valid and use_cache=True, use cached data
        3. Otherwise, fetch from GitHub API
        4. Store in cache for future use
        """
        activities_by_user = {}
        
        for user_login in request.user_logins:
            logger.info(f"Processing user: {user_login}")
            
            # Check cache first
            cached_prs = None
            if request.use_cache:
                should_refresh = self.cache.should_refresh(user_login)
                if not should_refresh:
                    cached_prs = self.cache.get_cached_prs(
                        user_login,
                        request.start_date,
                        request.end_date
                    )
            
            # Use cache or fetch fresh
            if cached_prs is not None:
                logger.debug(f"Using cached data for {user_login} ({len(cached_prs)} PRs)")
                prs = cached_prs
            else:
                logger.debug(f"Fetching fresh data for {user_login}")
                prs = self.pr_provider.get_user_prs(
                    user_login,
                    request.start_date,
                    request.end_date
                )
                
                # Store in cache
                if request.use_cache:
                    self.cache.store_prs(user_login, prs, self.clock.now())
            
            # Analyze activity for each date in range
            user = User(login=user_login)
            activities = []
            
            current_date = request.start_date
            while current_date <= request.end_date:
                activity = self.analyzer.analyze_daily_activity(
                    user,
                    prs,
                    current_date
                )
                activities.append(activity)
                
                # Move to next day
                from datetime import timedelta
                current_date += timedelta(days=1)
            
            activities_by_user[user_login] = activities
        
        return FetchPRsResponse(activities_by_user=activities_by_user)


@dataclass
class GenerateReportRequest:
    """Request to generate report"""
    start_date: date
    end_date: date
    output_format: str = "csv"
    exclude_users: List[str] = None
    use_cache: bool = True


@dataclass
class GenerateReportResponse:
    """Response with generated report"""
    report_path: str
    total_users: int
    total_prs: int
    prs_in_working_hours: int
    prs_outside_working_hours: int
    percentage_in_hours: float


@injectable
class GenerateReportUseCase:
    """Use case: Generate complete PR activity report"""
    
    def __init__(
        self,
        pr_provider: PullRequestProvider,
        fetch_prs_use_case: FetchPRsUseCase,
        reporter: Reporter
    ):
        self.pr_provider = pr_provider
        self.fetch_prs = fetch_prs_use_case
        self.reporter = reporter
    
    def execute(self, request: GenerateReportRequest) -> GenerateReportResponse:
        """
        Generate complete report
        
        Flow:
        1. Get team members from organization
        2. Filter excluded users
        3. Fetch PRs for all users (delegating to FetchPRsUseCase)
        4. Generate report file
        5. Return summary statistics
        """
        logger.info(f"Generating report: {request.start_date} to {request.end_date}")
        
        # Get team members
        logger.info("Fetching team members...")
        team_members = self.pr_provider.get_team_members()
        logger.info(f"Found {len(team_members)} team members")
        
        # Filter excluded users
        exclude_users = request.exclude_users or []
        filtered_members = [
            member for member in team_members
            if member not in exclude_users
        ]
        logger.info(f"Analyzing {len(filtered_members)} users (excluded {len(exclude_users)})")
        
        # Fetch PRs for all users
        fetch_request = FetchPRsRequest(
            user_logins=filtered_members,
            start_date=request.start_date,
            end_date=request.end_date,
            use_cache=request.use_cache
        )
        fetch_response = self.fetch_prs.execute(fetch_request)
        
        # Flatten activities (we only care about the report date)
        all_activities = []
        for activities in fetch_response.activities_by_user.values():
            # Filter to only include activities for the specific report date
            # (For now, assuming single-day reports, but could handle ranges)
            if activities:
                all_activities.extend(activities)
        
        # Generate report
        logger.info("Generating report file...")
        report_path = self.reporter.generate_daily_report(
            all_activities,
            request.start_date,  # Using start_date as report date
            request.output_format
        )
        
        # Generate summary
        summary = self.reporter.generate_summary(all_activities)
        
        return GenerateReportResponse(
            report_path=report_path,
            total_users=summary["total_users"],
            total_prs=summary["total_prs"],
            prs_in_working_hours=summary["prs_in_working_hours"],
            prs_outside_working_hours=summary["prs_outside_working_hours"],
            percentage_in_hours=summary["percentage_in_hours"]
        )
