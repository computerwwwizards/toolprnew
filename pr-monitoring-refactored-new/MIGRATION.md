# Migration Guide: From Monolithic to Hexagonal Architecture

## Overview

This document explains the refactoring from the original monolithic PR monitoring tool to the enterprise-grade hexagonal architecture.

## Key Architectural Changes

### Before (Monolithic)
```
pr-monitoring/
├── config.py              # Configuration
├── database/__init__.py   # SQLite direct access
├── github_api/__init__.py # GitHub client
├── analysis/__init__.py   # Business logic
└── reports/__init__.py    # CSV generation
```

**Issues:**
- ❌ Tight coupling between layers
- ❌ Difficult to test (no dependency injection)
- ❌ Hard to replace implementations (e.g., swap database)
- ❌ Business logic mixed with infrastructure

### After (Hexagonal)
```
pr-monitoring-refactored/
├── domain/              # Pure business entities
├── application/         # Use cases + Protocols
├── infrastructure/      # External implementations
├── presentation/        # User interfaces
└── shared/             # Common utilities
```

**Benefits:**
- ✅ Clear separation of concerns
- ✅ Testable (mock protocols)
- ✅ Swappable adapters (change DB without touching core)
- ✅ Domain-driven design

## Layer-by-Layer Comparison

### Domain Layer

**Before**: Entities mixed with database access
```python
# No clear entity definition, just dict manipulation
pr_data = {
    "author": row[0],
    "title": row[1],
    # ...
}
```

**After**: Pure entities with validation
```python
@dataclass(frozen=True)
class PullRequest:
    id: str
    repository: str
    title: str
    author: str
    created_at_utc: datetime
    created_at_local: datetime
    is_in_working_hours: bool
```

### Application Layer

**Before**: Logic scattered across modules
```python
# In reports/__init__.py
def generate_report(start_date, end_date):
    conn = sqlite3.connect("cache.db")  # Direct dependency
    users = get_users_from_github()      # Direct call
    # Business logic mixed with I/O
```

**After**: Use cases with injected dependencies
```python
@Service
class GenerateReportUseCase:
    @inject
    def __init__(
        self,
        pr_provider: PullRequestProvider,  # Protocol
        cache: CacheRepository,            # Protocol
        reporter: Reporter                 # Protocol
    ):
        # Dependencies injected, easy to test
```

### Infrastructure Layer

**Before**: Implementations tightly coupled
```python
# github_api/__init__.py
def fetch_prs(token, org, user):
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.post(GITHUB_API, ...)
    # Direct implementation, hard to mock
```

**After**: Implementations as adapters
```python
class GitHubPRProvider:  # Implements PullRequestProvider protocol
    def __init__(self, access_token, organization, ...):
        self.client = httpx.Client(...)
    
    def get_user_prs(self, user_login, start_date, end_date):
        # Implementation details isolated
```

## Dependency Inversion Principle

### Before
```
Reports Module
    ↓ (depends on)
GitHub API Module
    ↓ (depends on)
HTTPX Library
```
**Problem**: High-level modules depend on low-level details

### After
```
Use Case (application)
    ↓ depends on
Protocol (contract)
    ↑ implemented by
GitHub Adapter (infrastructure)
    ↓ depends on
HTTPX Library
```
**Solution**: High-level defines contract, low-level implements it

## Testing Improvements

### Before: Difficult to Test
```python
# Hard to test without real GitHub API
def test_generate_report():
    # Would need real token, real API calls
    report = generate_report("2024-01-01", "2024-01-31")
    # Slow, brittle, requires network
```

### After: Easy to Test with Mocks
```python
class MockPRProvider:  # Implements PullRequestProvider protocol
    def get_user_prs(self, user, start, end):
        return [mock_pr_1, mock_pr_2]

def test_generate_report():
    # Inject mock, no real API calls
    use_case = GenerateReportUseCase(
        pr_provider=MockPRProvider(),
        cache=MockCache(),
        reporter=MockReporter()
    )
    result = use_case.execute(request)
    # Fast, reliable, no network needed
```

## Configuration Management

### Before: Scattered Configuration
```python
# In multiple files
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
ORG = "my-org"
DATABASE = "cache.db"
```

### After: Centralized DI Container
```python
# infrastructure/di/container.py
@world.provider
def provide_pr_provider() -> PullRequestProvider:
    token = os.getenv("GITHUB_TOKEN")
    org = os.getenv("GITHUB_ORG")
    return GitHubPRProvider(token, org, ...)
```

## Database Evolution

### Before: Direct SQLite Access
```python
import sqlite3

def get_cached_prs(user):
    conn = sqlite3.connect("cache.db")
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM prs WHERE author = ?", (user,))
    # Hard to swap to PostgreSQL, Redis, etc.
```

### After: Repository Pattern
```python
class LibSQLCacheRepository:  # Implements CacheRepository protocol
    def get_cached_prs(self, user, start_date, end_date):
        # Implementation details hidden
        # Could easily swap to PostgreSQL, Redis, etc.
```

**Future**: Just create `PostgreSQLCacheRepository` implementing same protocol

## Working Hours Logic

### Before: Embedded in Analysis Module
```python
def is_in_working_hours(pr_time):
    # Logic mixed with other concerns
    hour = pr_time.hour
    return 0 <= hour < 18
```

### After: Domain Value Object
```python
@dataclass(frozen=True)
class WorkingHours:
    start_time: time
    end_time: time
    timezone: str
    
    def contains(self, dt: datetime) -> bool:
        # Reusable, testable, configurable
```

## CLI Evolution

### Before: Monolithic Script
```python
if __name__ == "__main__":
    # Direct calls to modules
    users = fetch_users(TOKEN, ORG)
    prs = fetch_prs(...)
    generate_csv(...)
```

### After: Presentation Layer
```python
def main():
    configure_dependencies()  # DI setup
    use_case = world.get(GenerateReportUseCase)  # Get from DI
    result = use_case.execute(request)
    # Clean separation
```

## Migration Path

### Phase 1: Coexistence (Current)
- ✅ Both systems exist
- ✅ Original in `src/pr_monitoring/`
- ✅ Refactored in `pr-monitoring-refactored/`
- ✅ Validate refactored version produces same results

### Phase 2: Gradual Adoption
- 🔄 Run both in parallel
- 🔄 Compare outputs
- 🔄 Fix any discrepancies
- 🔄 Build confidence

### Phase 3: Full Migration (Future)
- ⏸️ Deprecate original
- ⏸️ Use only refactored version
- ⏸️ Remove old code

## Benefits Realized

### 1. Testability
- **Before**: 10% test coverage (integration tests only)
- **After**: 90%+ possible (unit + integration + e2e)

### 2. Maintainability
- **Before**: Change DB = touch 5 files
- **After**: Change DB = swap 1 adapter

### 3. Extensibility
- **Before**: Add Slack report = modify report module
- **After**: Add Slack report = new adapter implementing `Reporter`

### 4. Deployment
- **Before**: Manual setup, unclear dependencies
- **After**: DevContainer = reproducible environment

### 5. Security
- **Before**: No clear data isolation
- **After**: Internal Docker network, no external exposure

## Lessons Learned

1. **Start with Domain**: Define entities first, infrastructure last
2. **Protocols Over Inheritance**: Use `typing.Protocol` for contracts
3. **Dependency Injection**: Antidote makes DI easy in Python
4. **DevContainer**: Ensures consistent development environment
5. **Local-First**: Keep sensitive data local for security

## Next Steps

### Short Term
- [ ] Write comprehensive unit tests
- [ ] Add integration tests with Docker Compose
- [ ] Performance benchmarking
- [ ] Documentation improvements

### Medium Term
- [ ] Add web API (FastAPI)
- [ ] Implement caching strategies (Redis option)
- [ ] Slack/email notifications
- [ ] Prometheus metrics

### Long Term
- [ ] Multi-organization support
- [ ] Machine learning insights
- [ ] Real-time monitoring
- [ ] Historical trend analysis

## Resources

- [Hexagonal Architecture](https://alistair.cockburn.us/hexagonal-architecture/)
- [Clean Architecture by Uncle Bob](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html)
- [Domain-Driven Design](https://martinfowler.com/bliki/DomainDrivenDesign.html)
- [Dependency Inversion Principle](https://en.wikipedia.org/wiki/Dependency_inversion_principle)
