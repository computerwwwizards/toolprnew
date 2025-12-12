"""
Presentation - CLI Entry Point
Command-line interface for PR monitoring
"""
import argparse
import logging
import sys
from datetime import date, datetime, timedelta
from antidote import world

from ..application.use_cases.pr_reporting import (
    GenerateReportUseCase,
    GenerateReportRequest,
    FetchPRsUseCase
)
from ..infrastructure.di.container import configure_dependencies, cleanup_dependencies


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger(__name__)


def parse_arguments():
    """Parse command-line arguments"""
    parser = argparse.ArgumentParser(
        description="GitHub Pull Request Monitoring Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        "--start-date",
        type=str,
        help="Start date for analysis (YYYY-MM-DD). Default: today"
    )
    
    parser.add_argument(
        "--end-date",
        type=str,
        help="End date for analysis (YYYY-MM-DD). Default: start-date"
    )
    
    parser.add_argument(
        "--format",
        type=str,
        choices=["csv", "json", "detailed"],
        default="csv",
        help="Output format (default: csv)"
    )
    
    parser.add_argument(
        "--exclude-users",
        type=str,
        nargs="*",
        help="Users to exclude from report"
    )
    
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )
    
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Disable cache and force fresh API calls"
    )
    
    return parser.parse_args()


def main():
    """Main entry point"""
    args = parse_arguments()
    
    # Configure logging level
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Parse dates
    try:
        if args.start_date:
            start_date = datetime.strptime(args.start_date, "%Y-%m-%d").date()
        else:
            start_date = date.today()
        
        if args.end_date:
            end_date = datetime.strptime(args.end_date, "%Y-%m-%d").date()
        else:
            end_date = start_date
        
        if end_date < start_date:
            logger.error("End date cannot be before start date")
            sys.exit(1)
            
    except ValueError as e:
        logger.error(f"Invalid date format: {e}")
        sys.exit(1)
    
    logger.info(f"Starting PR analysis: {start_date} to {end_date}")
    
    try:
        # Configure dependency injection
        configure_dependencies()
        
        # Import after configuration
        from ..infrastructure.di.container import (
            get_cache_repository,
            get_pr_provider,
            get_clock,
            get_reporter,
            get_activity_analyzer
        )
        
        # Manually instantiate use cases with dependencies
        fetch_prs_use_case = FetchPRsUseCase(
            pr_provider=get_pr_provider(),
            cache=get_cache_repository(),
            analyzer=get_activity_analyzer(),
            clock=get_clock()
        )
        
        generate_report = GenerateReportUseCase(
            pr_provider=get_pr_provider(),
            fetch_prs_use_case=fetch_prs_use_case,
            reporter=get_reporter()
        )
        
        # Create request
        request = GenerateReportRequest(
            start_date=start_date,
            end_date=end_date,
            output_format=args.format,
            exclude_users=args.exclude_users or [],
            use_cache=not args.no_cache
        )
        
        # Execute use case
        result = generate_report.execute(request)
        
        # Print results
        logger.info("=" * 60)
        logger.info("REPORT GENERATED SUCCESSFULLY")
        logger.info("=" * 60)
        logger.info(f"Report file: {result.report_path}")
        logger.info(f"Total users analyzed: {result.total_users}")
        logger.info(f"Total PRs: {result.total_prs}")
        logger.info(f"PRs in working hours: {result.prs_in_working_hours} ({result.percentage_in_hours:.1f}%)")
        logger.info(f"PRs outside working hours: {result.prs_outside_working_hours}")
        logger.info("=" * 60)
        
        # Cleanup
        cleanup_dependencies()
        
        return 0
        
    except KeyboardInterrupt:
        logger.warning("Process interrupted by user")
        cleanup_dependencies()
        return 130
        
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        cleanup_dependencies()
        return 1


if __name__ == "__main__":
    sys.exit(main())
