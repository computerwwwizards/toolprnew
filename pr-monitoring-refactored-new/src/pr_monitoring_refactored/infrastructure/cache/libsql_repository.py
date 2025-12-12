"""
Infrastructure - LibSQL/Turso Cache Repository
Persistent cache using Turso local (libSQL) over HTTP
"""
import json
import logging
from datetime import date, datetime, timedelta
from typing import Optional
import httpx

from ...domain.entities import PullRequest


logger = logging.getLogger(__name__)


class LibSQLCacheRepository:
    """
    Cache implementation using Turso local (libSQL server)
    Connects via HTTP/REST API for compatibility
    """
    
    def __init__(self, database_url: str, auth_token: Optional[str] = None):
        """
        Initialize LibSQL cache
        
        Args:
            database_url: URL to libSQL server (e.g., http://turso:8080)
            auth_token: Optional authentication token for production
        """
        self.database_url = database_url.rstrip('/')
        self.auth_token = auth_token
        self.client = httpx.Client(timeout=30.0)
        
        self._initialize_schema()
    
    def _initialize_schema(self):
        """Create tables if they don't exist"""
        schema_sql = """
        CREATE TABLE IF NOT EXISTS prs (
            id TEXT PRIMARY KEY,
            repo TEXT NOT NULL,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            created_at_utc TEXT NOT NULL,
            created_at_local TEXT NOT NULL,
            is_in_working_hours INTEGER NOT NULL,
            raw_json TEXT NOT NULL,
            fetched_at TEXT NOT NULL
        );
        
        CREATE INDEX IF NOT EXISTS idx_prs_author ON prs(author);
        CREATE INDEX IF NOT EXISTS idx_prs_created_at ON prs(created_at_local);
        CREATE INDEX IF NOT EXISTS idx_prs_fetched_at ON prs(fetched_at);
        
        CREATE TABLE IF NOT EXISTS cache_metadata (
            user_login TEXT PRIMARY KEY,
            last_fetched_at TEXT NOT NULL,
            pr_count INTEGER NOT NULL DEFAULT 0
        );
        
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            started_at TEXT NOT NULL,
            finished_at TEXT,
            params_json TEXT,
            success INTEGER DEFAULT 1
        );
        """
        
        try:
            self._execute_sql(schema_sql)
            logger.info("LibSQL cache schema initialized")
        except Exception as e:
            logger.error(f"Failed to initialize schema: {e}")
            raise
    
    def _execute_sql(self, sql: str, params: Optional[dict] = None) -> dict:
        """Execute SQL via libSQL HTTP API"""
        payload = {
            "requests": [{"type": "execute", "stmt": {"sql": sql}}]
        }
        
        headers = {"Content-Type": "application/json"}
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"
        
        response = self.client.post(
            f"{self.database_url}/v2/pipeline",
            json=payload,
            headers=headers
        )
        
        if response.status_code != 200:
            raise Exception(f"LibSQL error: {response.status_code} - {response.text}")
        
        return response.json()
    
    def _query_sql(self, sql: str, params: Optional[dict] = None) -> list[dict]:
        """Query SQL and return results"""
        result = self._execute_sql(sql, params)
        
        if not result.get("results"):
            return []
        
        # Parse results
        first_result = result["results"][0]
        if "rows" not in first_result:
            return []
        
        rows = first_result["rows"]
        columns = first_result.get("columns", [])
        
        # Convert to list of dicts
        return [
            {columns[i]: row[i] for i in range(len(columns))}
            for row in rows
        ]
    
    def get_cached_prs(
        self,
        user_login: str,
        start_date: date,
        end_date: date
    ) -> Optional[list[PullRequest]]:
        """Retrieve cached PRs for user within date range"""
        try:
            sql = """
            SELECT raw_json, created_at_local
            FROM prs
            WHERE author = :author
                AND DATE(created_at_local) BETWEEN :start_date AND :end_date
            ORDER BY created_at_local DESC
            """
            
            params = {
                "author": user_login,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat()
            }
            
            rows = self._query_sql(sql, params)
            
            if not rows:
                logger.debug(f"No cached PRs found for {user_login}")
                return None
            
            # Deserialize PRs
            prs = []
            for row in rows:
                pr_data = json.loads(row["raw_json"])
                pr = PullRequest(
                    id=pr_data["id"],
                    repository=pr_data["repository"],
                    title=pr_data["title"],
                    author=pr_data["author"],
                    created_at_utc=datetime.fromisoformat(pr_data["created_at_utc"]),
                    created_at_local=datetime.fromisoformat(pr_data["created_at_local"]),
                    is_in_working_hours=pr_data["is_in_working_hours"]
                )
                prs.append(pr)
            
            logger.debug(f"Retrieved {len(prs)} cached PRs for {user_login}")
            return prs
            
        except Exception as e:
            logger.warning(f"Failed to retrieve cached PRs: {e}")
            return None
    
    def store_prs(
        self,
        user_login: str,
        prs: list[PullRequest],
        fetched_at: datetime
    ) -> None:
        """Store PRs in cache"""
        try:
            # Delete existing PRs for this user (replace strategy)
            delete_sql = "DELETE FROM prs WHERE author = :author"
            self._execute_sql(delete_sql, {"author": user_login})
            
            # Insert new PRs
            for pr in prs:
                pr_json = json.dumps({
                    "id": pr.id,
                    "repository": pr.repository,
                    "title": pr.title,
                    "author": pr.author,
                    "created_at_utc": pr.created_at_utc.isoformat(),
                    "created_at_local": pr.created_at_local.isoformat(),
                    "is_in_working_hours": pr.is_in_working_hours
                })
                
                insert_sql = """
                INSERT INTO prs (
                    id, repo, title, author,
                    created_at_utc, created_at_local,
                    is_in_working_hours, raw_json, fetched_at
                ) VALUES (
                    :id, :repo, :title, :author,
                    :created_at_utc, :created_at_local,
                    :is_in_working_hours, :raw_json, :fetched_at
                )
                """
                
                params = {
                    "id": pr.id,
                    "repo": pr.repository,
                    "title": pr.title,
                    "author": pr.author,
                    "created_at_utc": pr.created_at_utc.isoformat(),
                    "created_at_local": pr.created_at_local.isoformat(),
                    "is_in_working_hours": 1 if pr.is_in_working_hours else 0,
                    "raw_json": pr_json,
                    "fetched_at": fetched_at.isoformat()
                }
                
                self._execute_sql(insert_sql, params)
            
            # Update metadata
            metadata_sql = """
            INSERT OR REPLACE INTO cache_metadata (user_login, last_fetched_at, pr_count)
            VALUES (:user_login, :fetched_at, :pr_count)
            """
            
            self._execute_sql(metadata_sql, {
                "user_login": user_login,
                "fetched_at": fetched_at.isoformat(),
                "pr_count": len(prs)
            })
            
            logger.info(f"Stored {len(prs)} PRs for {user_login} in cache")
            
        except Exception as e:
            logger.error(f"Failed to store PRs in cache: {e}")
            raise
    
    def get_last_fetch_time(self, user_login: str) -> Optional[datetime]:
        """Get the last time PRs were fetched for a user"""
        try:
            sql = "SELECT last_fetched_at FROM cache_metadata WHERE user_login = :user_login"
            rows = self._query_sql(sql, {"user_login": user_login})
            
            if rows:
                return datetime.fromisoformat(rows[0]["last_fetched_at"])
            return None
            
        except Exception as e:
            logger.warning(f"Failed to get last fetch time: {e}")
            return None
    
    def should_refresh(self, user_login: str, max_age_hours: int = 24) -> bool:
        """Check if cache should be refreshed based on age"""
        last_fetch = self.get_last_fetch_time(user_login)
        
        if last_fetch is None:
            return True
        
        age = datetime.now() - last_fetch
        return age > timedelta(hours=max_age_hours)
    
    def close(self):
        """Close HTTP client"""
        self.client.close()
