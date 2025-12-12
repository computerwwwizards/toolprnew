#!/bin/bash
# Quick setup and run script for PR Monitoring (Refactored)

set -e  # Exit on error

echo "🚀 PR Monitoring - Enterprise Edition"
echo "======================================"
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    echo "⚠️  .env file not found!"
    echo "Creating from template..."
    cp .env.example .env
    echo "✅ Created .env file"
    echo ""
    echo "⚠️  IMPORTANT: Edit .env with your GitHub credentials before running!"
    echo "   Required: GITHUB_TOKEN and GITHUB_ORG"
    exit 1
fi

# Check if running in DevContainer
if [ -f /.dockerenv ] || [ -n "$REMOTE_CONTAINERS" ]; then
    echo "📦 Running in DevContainer"
    MODE="devcontainer"
else
    echo "💻 Running locally"
    MODE="local"
    
    # Check if Docker is available for Turso
    if ! command -v docker &> /dev/null; then
        echo "⚠️  Docker not found. Install Docker to use Turso cache."
        echo "   Continuing without cache..."
        export DATABASE_URL="sqlite://./pr_monitoring.db"
    else
        # Start Turso if not running
        if ! docker ps | grep -q turso-local; then
            echo "🗄️  Starting Turso local database..."
            docker run -d \
                --name turso-local \
                -p 8080:8080 \
                -v "$(pwd)/data:/var/lib/sqld" \
                ghcr.io/tursodatabase/libsql-server:latest
            
            echo "⏳ Waiting for Turso to be ready..."
            sleep 3
        fi
    fi
fi

# Load environment
if [ -f .env ]; then
    export $(cat .env | grep -v '^#' | xargs)
fi

# Install dependencies if needed
if [ ! -d .venv ] && [ "$MODE" = "local" ]; then
    echo "📦 Installing dependencies..."
    uv sync
fi

# Run the analysis
echo ""
echo "🔍 Running PR analysis..."
echo "======================================"
echo ""

if [ "$MODE" = "devcontainer" ]; then
    python -m src.pr_monitoring_refactored.presentation.cli "$@"
else
    uv run python -m src.pr_monitoring_refactored.presentation.cli "$@"
fi

echo ""
echo "✅ Analysis complete!"
