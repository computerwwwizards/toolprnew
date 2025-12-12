#!/usr/bin/env python3
"""
Smoke test for PR Monitoring Refactored
Validates all components are properly configured
"""
import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root / "src"))

def test_imports():
    """Test that all modules can be imported"""
    print("✓ Testing imports...")
    
    try:
        from pr_monitoring_refactored.domain import entities
        from pr_monitoring_refactored.application.contracts import ports
        from pr_monitoring_refactored.application.use_cases import pr_reporting
        from pr_monitoring_refactored.infrastructure.cache import libsql_repository
        from pr_monitoring_refactored.infrastructure.github import github_provider
        from pr_monitoring_refactored.infrastructure.clock import real_clock
        from pr_monitoring_refactored.infrastructure.reporting import csv_reporter
        from pr_monitoring_refactored.infrastructure.analysis import activity_analyzer
        from pr_monitoring_refactored.infrastructure.di import container
        from pr_monitoring_refactored.presentation import cli
        print("  ✅ All modules imported successfully")
        return True
    except ImportError as e:
        print(f"  ❌ Import failed: {e}")
        return False


def test_domain_entities():
    """Test domain entity creation"""
    print("✓ Testing domain entities...")
    
    try:
        from pr_monitoring_refactored.domain.entities import (
            PullRequest, User, DailyActivity, WorkingHours
        )
        from datetime import datetime, time, date
        import pytz
        
        # Create working hours
        wh = WorkingHours(
            start_time=time(0, 0),
            end_time=time(18, 0),
            timezone="America/Lima"
        )
        
        # Create user
        user = User(login="testuser")
        
        # Create PR
        tz = pytz.timezone("America/Lima")
        now = datetime.now(tz)
        pr = PullRequest(
            id="test-id",
            repository="test/repo",
            title="Test PR",
            author="testuser",
            created_at_utc=now,
            created_at_local=now,
            is_in_working_hours=True
        )
        
        # Create activity
        activity = DailyActivity(
            user=user,
            date=date.today(),
            pull_requests=[pr],
            total_prs=1,
            prs_in_working_hours=1,
            prs_outside_working_hours=0
        )
        
        print(f"  ✅ Domain entities created: {activity.user.login} - {activity.total_prs} PRs")
        return True
        
    except Exception as e:
        print(f"  ❌ Domain entity test failed: {e}")
        return False


def test_environment():
    """Test environment configuration"""
    print("✓ Testing environment...")
    
    required_vars = ["GITHUB_TOKEN", "GITHUB_ORG"]
    missing = []
    
    for var in required_vars:
        if not os.getenv(var):
            missing.append(var)
    
    if missing:
        print(f"  ⚠️  Missing environment variables: {', '.join(missing)}")
        print(f"     (This is OK for testing, but required for actual runs)")
        return True
    else:
        print(f"  ✅ Environment configured")
        return True


def test_database_connection():
    """Test database connectivity (optional)"""
    print("✓ Testing database connection...")
    
    try:
        import httpx
        database_url = os.getenv("DATABASE_URL", "http://localhost:8080")
        
        client = httpx.Client(timeout=5.0)
        response = client.get(f"{database_url}/health")
        
        if response.status_code == 200:
            print(f"  ✅ Database accessible at {database_url}")
            client.close()
            return True
        else:
            print(f"  ⚠️  Database returned {response.status_code}")
            print(f"     (This is OK if not using DevContainer)")
            client.close()
            return True
            
    except Exception as e:
        print(f"  ⚠️  Database not accessible: {e}")
        print(f"     (This is OK if running locally without Docker)")
        return True


def main():
    """Run all smoke tests"""
    print("=" * 60)
    print("PR Monitoring - Smoke Test")
    print("=" * 60)
    print()
    
    tests = [
        test_imports,
        test_domain_entities,
        test_environment,
        test_database_connection,
    ]
    
    results = []
    for test in tests:
        try:
            result = test()
            results.append(result)
        except Exception as e:
            print(f"  ❌ Test crashed: {e}")
            results.append(False)
        print()
    
    # Summary
    print("=" * 60)
    passed = sum(results)
    total = len(results)
    
    if passed == total:
        print(f"✅ All tests passed ({passed}/{total})")
        print("=" * 60)
        return 0
    else:
        print(f"⚠️  Some tests had issues ({passed}/{total} passed)")
        print("=" * 60)
        return 1


if __name__ == "__main__":
    sys.exit(main())
