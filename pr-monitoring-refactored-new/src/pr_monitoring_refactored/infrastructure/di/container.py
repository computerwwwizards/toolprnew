"""
Infrastructure - Dependency Injection Container
Antidote DI configuration and wiring
"""
import logging
import os
from datetime import time
from antidote import world, injectable

from ...domain.entities import WorkingHours
from ...application.contracts.ports import (
    PullRequestProvider,
    CacheRepository,
    Reporter,
    Clock,
    ActivityAnalyzer
)
from ..cache.libsql_repository import LibSQLCacheRepository
from ..github.github_provider import GitHubPRProvider
from ..clock.real_clock import RealClock
from ..reporting.csv_reporter import CSVReporter
from ..analysis.activity_analyzer import SimpleActivityAnalyzer


logger = logging.getLogger(__name__)


# Configuration singletons
_working_hours = None
_cache_repository = None
_pr_provider = None
_clock = None
_reporter = None
_activity_analyzer = None


def configure_dependencies():
    """Configure all dependency injection bindings"""
    global _working_hours, _cache_repository, _pr_provider, _clock, _reporter, _activity_analyzer
    
    # Load configuration from environment
    github_token = os.getenv("GITHUB_TOKEN")
    github_org = os.getenv("GITHUB_ORG")
    github_team = os.getenv("GITHUB_TEAM")  # Optional team filter
    exclude_users = os.getenv("EXCLUDE_USERS", "")  # Comma-separated exclusions
    exclusions = [u.strip() for u in exclude_users.split(",") if u.strip()]
    timezone = os.getenv("TIMEZONE", "America/Lima")
    
    # Working hours configuration
    work_start_hour = int(os.getenv("WORK_START_HOUR", "0"))
    work_start_minute = int(os.getenv("WORK_START_MINUTE", "0"))
    work_end_hour = int(os.getenv("WORK_END_HOUR", "18"))
    work_end_minute = int(os.getenv("WORK_END_MINUTE", "0"))
    
    _working_hours = WorkingHours(
        start_time=time(work_start_hour, work_start_minute),
        end_time=time(work_end_hour, work_end_minute),
        timezone=timezone
    )
    
    # Database configuration
    database_url = os.getenv("DATABASE_URL", "http://turso:8080")
    database_token = os.getenv("DATABASE_TOKEN")
    
    # Output configuration
    output_dir = os.getenv("OUTPUT_DIR", ".")
    
    # Initialize singletons
    _cache_repository = LibSQLCacheRepository(
        database_url=database_url,
        auth_token=database_token
    )
    
    if not github_token or not github_org:
        raise ValueError("GITHUB_TOKEN and GITHUB_ORG environment variables are required")
    
    logger.info(f"Configuration: org={github_org}, team={github_team or 'all'}, exclusions={len(exclusions)}")
    
    _pr_provider = GitHubPRProvider(
        access_token=github_token,
        organization=github_org,
        working_hours=_working_hours,
        timezone=timezone,
        team=github_team,
        exclusions=exclusions
    )
    
    _clock = RealClock(timezone=timezone)
    _reporter = CSVReporter(output_dir=output_dir)
    _activity_analyzer = SimpleActivityAnalyzer(working_hours=_working_hours)
    
    logger.info("Dependency injection configured")


def get_cache_repository() -> CacheRepository:
    """Get cache repository singleton"""
    if _cache_repository is None:
        raise RuntimeError("Dependencies not configured. Call configure_dependencies() first.")
    return _cache_repository


def get_pr_provider() -> PullRequestProvider:
    """Get PR provider singleton"""
    if _pr_provider is None:
        raise RuntimeError("Dependencies not configured. Call configure_dependencies() first.")
    return _pr_provider


def get_clock() -> Clock:
    """Get clock singleton"""
    if _clock is None:
        raise RuntimeError("Dependencies not configured. Call configure_dependencies() first.")
    return _clock


def get_reporter() -> Reporter:
    """Get reporter singleton"""
    if _reporter is None:
        raise RuntimeError("Dependencies not configured. Call configure_dependencies() first.")
    return _reporter


def get_activity_analyzer() -> ActivityAnalyzer:
    """Get activity analyzer singleton"""
    if _activity_analyzer is None:
        raise RuntimeError("Dependencies not configured. Call configure_dependencies() first.")
    return _activity_analyzer


def cleanup_dependencies():
    """Clean up resources (close connections, etc.)"""
    global _cache_repository, _pr_provider
    
    try:
        if _cache_repository and hasattr(_cache_repository, 'close'):
            _cache_repository.close()
    except Exception as e:
        logger.warning(f"Failed to close cache repository: {e}")
    
    try:
        if _pr_provider and hasattr(_pr_provider, 'close'):
            _pr_provider.close()
    except Exception as e:
        logger.warning(f"Failed to close PR provider: {e}")
    
    logger.info("Dependencies cleaned up")
