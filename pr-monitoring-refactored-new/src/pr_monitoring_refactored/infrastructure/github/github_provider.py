"""
Infrastructure - GitHub Pull Request Provider
GraphQL API client for fetching PRs
"""
import logging
import os
from datetime import date, datetime
from typing import Optional
import httpx
import pytz

from ...domain.entities import PullRequest, WorkingHours


logger = logging.getLogger(__name__)


class GitHubPRProvider:
    """GitHub API client for fetching pull requests"""
    
    def __init__(
        self,
        access_token: str,
        organization: str,
        working_hours: WorkingHours,
        timezone: str = "America/Lima",
        team: str = None,
        exclusions: list[str] = None
    ):
        """
        Initialize GitHub provider
        
        Args:
            access_token: GitHub personal access token
            organization: GitHub organization name
            working_hours: Working hours configuration
            timezone: Local timezone (default: America/Lima)
            team: GitHub team slug (optional, filters to specific team)
            exclusions: List of usernames to exclude from reports
        """
        self.access_token = access_token
        self.organization = organization
        self.team = team
        self.exclusions = set(exclusions or [])
        self.working_hours = working_hours
        self.timezone = pytz.timezone(timezone)
        self.api_url = "https://api.github.com/graphql"
        
        self.client = httpx.Client(
            timeout=60.0,
            headers={
                "Authorization": f"Bearer {access_token}",
                "User-Agent": "PR-Monitoring-Tool/2.0",
                "Accept": "application/vnd.github.v4+json"
            }
        )
    
    def get_team_members(self) -> list[str]:
        """Get team members, either from specific team or all org, with exclusions applied"""
        if self.team:
            logger.info(f"Fetching team members from team: {self.team}")
            members = self._get_team_members_from_team()
        else:
            logger.info(f"Fetching all org members")
            members = self._get_all_org_members()
        
        # Apply exclusions
        if self.exclusions:
            filtered = [m for m in members if m not in self.exclusions]
            logger.info(f"Filtered {len(members) - len(filtered)} excluded users ({len(filtered)} remaining)")
            return filtered
        return members
    
    def _get_team_members_from_team(self) -> list[str]:
        """Get members from specific team"""
        query = """
        query($org: String!, $team: String!, $cursor: String) {
            organization(login: $org) {
                team(slug: $team) {
                    members(first: 100, after: $cursor) {
                        pageInfo { hasNextPage endCursor }
                        nodes { login }
                    }
                }
            }
        }
        """
        
        members = []
        cursor = None
        
        while True:
            variables = {"org": self.organization, "team": self.team, "cursor": cursor}
            response = self._execute_graphql(query, variables)
            
            if not response or "data" not in response:
                break
            
            org_data = response["data"].get("organization", {})
            team_data = org_data.get("team", {})
            members_data = team_data.get("members", {})
            
            for node in members_data.get("nodes", []):
                if node and "login" in node:
                    members.append(node["login"])
            
            page_info = members_data.get("pageInfo", {})
            if not page_info.get("hasNextPage"):
                break
            
            cursor = page_info.get("endCursor")
        
        logger.info(f"Found {len(members)} members in team")
        return members
    
    def _get_all_org_members(self) -> list[str]:
        """Get all organization members"""
        query = """
        query($org: String!, $cursor: String) {
            organization(login: $org) {
                membersWithRole(first: 100, after: $cursor) {
                    pageInfo {
                        hasNextPage
                        endCursor
                    }
                    nodes {
                        login
                    }
                }
            }
        }
        """
        
        members = []
        cursor = None
        
        while True:
            variables = {"org": self.organization, "cursor": cursor}
            response = self._execute_graphql(query, variables)
            
            if not response or "data" not in response:
                break
            
            org_data = response["data"].get("organization", {})
            members_data = org_data.get("membersWithRole", {})
            
            for node in members_data.get("nodes", []):
                if node and "login" in node:
                    members.append(node["login"])
            
            page_info = members_data.get("pageInfo", {})
            if not page_info.get("hasNextPage"):
                break
            
            cursor = page_info.get("endCursor")
        
        logger.info(f"Found {len(members)} team members in {self.organization}")
        return members
    
    def get_user_prs(
        self,
        user_login: str,
        start_date: date,
        end_date: date
    ) -> list[PullRequest]:
        """Fetch PRs created by user within date range"""
        query = """
        query($searchQuery: String!, $cursor: String) {
            search(query: $searchQuery, type: ISSUE, first: 100, after: $cursor) {
                pageInfo {
                    hasNextPage
                    endCursor
                }
                nodes {
                    ... on PullRequest {
                        id
                        title
                        repository {
                            nameWithOwner
                        }
                        author {
                            login
                        }
                        createdAt
                    }
                }
            }
        }
        """
        
        # Build search query
        search_query = (
            f"org:{self.organization} "
            f"author:{user_login} "
            f"is:pr "
            f"created:{start_date.isoformat()}..{end_date.isoformat()}"
        )
        
        prs = []
        cursor = None
        
        while True:
            variables = {"searchQuery": search_query, "cursor": cursor}
            response = self._execute_graphql(query, variables)
            
            if not response or "data" not in response:
                break
            
            search_data = response["data"].get("search", {})
            
            for node in search_data.get("nodes", []):
                if not node or "id" not in node:
                    continue
                
                # Parse and convert timestamps
                created_at_str = node.get("createdAt")
                if not created_at_str:
                    continue
                
                created_at_utc = datetime.fromisoformat(
                    created_at_str.replace("Z", "+00:00")
                )
                created_at_local = created_at_utc.astimezone(self.timezone)
                
                # Check if PR is within working hours
                is_in_working_hours = self.working_hours.contains(created_at_local)
                
                pr = PullRequest(
                    id=node["id"],
                    repository=node["repository"]["nameWithOwner"],
                    title=node["title"],
                    author=node["author"]["login"],
                    created_at_utc=created_at_utc,
                    created_at_local=created_at_local,
                    is_in_working_hours=is_in_working_hours
                )
                
                prs.append(pr)
            
            page_info = search_data.get("pageInfo", {})
            if not page_info.get("hasNextPage"):
                break
            
            cursor = page_info.get("endCursor")
        
        logger.debug(f"Fetched {len(prs)} PRs for {user_login}")
        return prs
    
    def _execute_graphql(self, query: str, variables: dict) -> Optional[dict]:
        """Execute GraphQL query with error handling"""
        try:
            response = self.client.post(
                self.api_url,
                json={"query": query, "variables": variables}
            )
            
            response.raise_for_status()
            result = response.json()
            
            if "errors" in result:
                logger.error(f"GraphQL errors: {result['errors']}")
                return None
            
            return result
            
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error {e.response.status_code}: {e.response.text}")
            return None
        except Exception as e:
            logger.error(f"GraphQL request failed: {e}")
            return None
    
    def close(self):
        """Close HTTP client"""
        self.client.close()
