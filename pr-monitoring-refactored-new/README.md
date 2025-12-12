# PR Monitoring - Refactored (Enterprise Edition)

##  Architecture

This is a complete refactoring of the PR monitoring tool using **hexagonal architecture** (ports & adapters), following clean architecture principles and domain-driven design.

### Key Features

-  **Hexagonal Architecture**: Clean separation of concerns with domain, application, and infrastructure layers
-  **Dependency Injection**: Using Antidote for IoC and testability
-  **Protocol-based Contracts**: Type-safe interfaces using Python's `typing.Protocol`
-  **Local-First Security**: All data remains local, no external exposure
-  **Turso/libSQL Cache**: Local SQLite-compatible database for intelligent caching
-  **DevContainer Ready**: Reproducible development environment with Docker Compose
-  **Timezone-Aware**: Accurate working hours detection (America/Lima)

##  Project Structure

```
pr-monitoring-refactored/
├── src/
│   └── pr_monitoring_refactored/
│       ├── domain/              # Business entities and value objects
│       │   └── entities.py      # PullRequest, User, DailyActivity, WorkingHours
│       ├── application/         # Use cases and business logic
│       │   ├── contracts/
│       │   │   └── ports.py     # Protocol contracts (interfaces)
│       │   └── use_cases/
│       │       └── pr_reporting.py  # FetchPRs, GenerateReport
│       ├── infrastructure/      # External implementations
│       │   ├── cache/
│       │   │   └── libsql_repository.py  # Turso cache
│       │   ├── github/
│       │   │   └── github_provider.py    # GitHub API client
│       │   ├── clock/
│       │   │   └── real_clock.py         # System clock
│       │   ├── reporting/
│       │   │   └── csv_reporter.py       # CSV/JSON reports
│       │   ├── analysis/
│       │   │   └── activity_analyzer.py  # Activity analyzer
│       │   └── di/
│       │       └── container.py          # Antidote DI config
│       ├── presentation/        # User interfaces
│       │   └── cli.py          # Command-line interface
│       └── shared/             # Common utilities
├── .devcontainer/
│   ├── devcontainer.json       # VSCode DevContainer config
│   ├── docker-compose.yml      # Services orchestration
│   └── Dockerfile              # Python + uv image
├── pyproject.toml              # Project dependencies (uv)
├── .env.example                # Environment variables template
└── README.md                   # This file
```

##  Quick Start

### Option 1: DevContainer (Recommended)

1. **Prerequisites**: Install [Docker](https://www.docker.com/) and [VSCode with Dev Containers extension](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers)

2. **Configure environment**:
   ```bash
   cp .env.example .env
   # Edit .env with your GitHub token and organization
   ```

3. **Open in DevContainer**:
   - Open project in VSCode
   - Press `Ctrl+Shift+P` (or `Cmd+Shift+P` on Mac)
   - Select "Dev Containers: Reopen in Container"
   - Wait for container to build and start

4. **Run analysis**:
   ```bash
   # Inside DevContainer terminal
   uv run python -m src.pr_monitoring_refactored.presentation.cli
   ```

### Option 2: Local Development

1. **Prerequisites**: Python 3.10+ and [uv](https://github.com/astral-sh/uv)

2. **Install dependencies**:
   ```bash
   uv sync
   ```

3. **Start Turso locally** (optional, or use SQLite):
   ```bash
   docker run -d \
     --name turso-local \
     -p 8080:8080 \
     -v $(pwd)/data:/var/lib/sqld \
     ghcr.io/tursodatabase/libsql-server:latest
   ```

4. **Configure environment**:
   ```bash
   cp .env.example .env
   # Edit .env file
   ```

5. **Run analysis**:
   ```bash
   uv run python -m src.pr_monitoring_refactored.presentation.cli --help
   ```

##  Usage Examples

### Basic Analysis (Today)
```bash
uv run python -m src.pr_monitoring_refactored.presentation.cli
```

### Date Range Analysis
```bash
uv run python -m src.pr_monitoring_refactored.presentation.cli \
  --start-date 2024-12-01 \
  --end-date 2024-12-15
```

### Detailed Report (with PR details)
```bash
uv run python -m src.pr_monitoring_refactored.presentation.cli \
  --format detailed
```

### JSON Output
```bash
uv run python -m src.pr_monitoring_refactored.presentation.cli \
  --format json
```

### Exclude Specific Users
```bash
uv run python -m src.pr_monitoring_refactored.presentation.cli \
  --exclude-users bot-user intern-account
```

### Force Fresh Data (no cache)
```bash
uv run python -m src.pr_monitoring_refactored.presentation.cli \
  --no-cache
```

### Verbose Logging
```bash
uv run python -m src.pr_monitoring_refactored.presentation.cli \
  --verbose
```

## 🔐 Security & Privacy

### Data Remains Local

- **Internal Docker Network**: Services communicate only through private Docker network
- **No Port Exposure**: Turso database not exposed externally
- **No External Services**: All data processing happens locally
- **Token Security**: GitHub token stored in environment variables, never committed

### Environment Variables

```bash
# Required
GITHUB_TOKEN=ghp_...        # GitHub Personal Access Token
GITHUB_ORG=your-org         # Organization name

# Optional (with defaults)
WORK_START_HOUR=0           # Working hours start (24h format)
WORK_END_HOUR=18            # Working hours end
TIMEZONE=America/Lima       # Local timezone
DATABASE_URL=http://turso:8080  # Turso connection (internal)
OUTPUT_DIR=.                # Report output directory
```

##  Testing

```bash
# Run tests
uv run pytest

# With coverage
uv run pytest --cov=src

# Type checking
uv run mypy src
```

##  Architecture Details

### Domain Layer
- **Pure business logic**: No dependencies on external frameworks
- **Immutable entities**: Using frozen dataclasses
- **Value objects**: WorkingHours with validation

### Application Layer
- **Use cases**: FetchPRsUseCase, GenerateReportUseCase
- **Protocol contracts**: Abstract interfaces for infrastructure
- **Dependency injection**: Using Antidote's @inject decorator

### Infrastructure Layer
- **Adapters**: Concrete implementations of protocols
- **External integrations**: GitHub API, Turso database, file system
- **DI container**: Wiring all dependencies

### Presentation Layer
- **CLI**: Command-line interface with argparse
- **Future**: Could add web API, Slack bot, etc.

##  Dependency Flow

```
CLI (presentation)
  ↓ depends on
Use Cases (application)
  ↓ depends on
Protocols (contracts)
  ↑ implemented by
Adapters (infrastructure)
  ↓ use
Domain Entities
```

##  Performance

- **Intelligent Caching**: PRs are immutable, aggressive cache valid
- **Minimal API Calls**: Respects GitHub rate limits
- **Parallel Fetching**: Could fetch multiple users concurrently (future)
- **libSQL Performance**: Fast SQLite-compatible queries

##  Development

### Adding New Features

1. **Define domain entity** in `domain/entities.py` (if needed)
2. **Define protocol** in `application/contracts/ports.py`
3. **Implement use case** in `application/use_cases/`
4. **Implement adapter** in `infrastructure/`
5. **Wire in DI container** in `infrastructure/di/container.py`
6. **Update CLI** in `presentation/cli.py`

### Code Style

```bash
# Format code
uv run ruff format src

# Lint
uv run ruff check src

# Fix auto-fixable issues
uv run ruff check --fix src
```

##  Migration from Original

The original system (`pr-monitoring-python/src/pr_monitoring/`) remains functional. This refactored version offers:

-  Better testability (dependency injection)
-  Easier maintenance (clear boundaries)
-  Extensibility (new adapters without changing core)
-  Type safety (protocols and mypy)
-  Professional architecture (hexagonal/clean)

Both versions can coexist. Once validated, the refactored version can replace the original.

##  Troubleshooting

### "GITHUB_TOKEN not found"
- Ensure `.env` file exists with proper values
- DevContainer: Restart container after adding `.env`

### "Cannot connect to Turso"
- Ensure Docker Compose services are running: `docker compose ps`
- Check health: `docker compose exec turso curl http://localhost:8080/health`

### "No PRs found"
- Verify date range includes PR activity
- Check GitHub organization name is correct
- Ensure token has required permissions: `repo`, `read:org`

### "Import errors"
- Ensure dependencies installed: `uv sync`
- Check PYTHONPATH includes project root

##  Resources

- [Hexagonal Architecture](https://alistair.cockburn.us/hexagonal-architecture/)
- [Clean Architecture](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html)
- [Antidote Documentation](https://antidote.readthedocs.io/)
- [Turso libSQL](https://turso.tech/libsql)

##  License

Internal tool - Confidential
