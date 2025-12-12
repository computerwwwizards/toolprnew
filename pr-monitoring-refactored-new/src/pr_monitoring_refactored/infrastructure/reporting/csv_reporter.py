"""
Infrastructure - CSV Reporter Implementation
"""
import csv
import json
import logging
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Optional

from ...domain.entities import DailyActivity


logger = logging.getLogger(__name__)


class CSVReporter:
    """Generate CSV reports from daily activities"""
    
    def __init__(self, output_dir: str = "."):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
    
    def generate_daily_report(
        self,
        activities: list[DailyActivity],
        report_date: date,
        format: str = "csv"
    ) -> str:
        """
        Generate daily activity report
        
        Args:
            activities: List of daily activities
            report_date: Report date
            format: Output format (csv, json, detailed)
        
        Returns:
            Path to generated report file
        """
        if format == "json":
            return self._generate_json_report(activities, report_date)
        elif format == "detailed":
            return self._generate_detailed_report(activities, report_date)
        else:
            return self._generate_csv_report(activities, report_date)
    
    def _generate_csv_report(self, activities: list[DailyActivity], report_date: date) -> str:
        """Generate simple CSV report with PR times"""
        filename = self.output_dir / f"pr_report_{report_date.isoformat()}.csv"
        
        with open(filename, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Usuario",
                "Número de PRs",
                "Hizo PR",
                "Horas de PRs (Lima)"
            ])
            
            for activity in sorted(activities, key=lambda a: a.user.login):
                # Extract PR times (local time, only HH:MM:SS)
                pr_times = [pr.created_at_local.strftime("%H:%M:%S") for pr in activity.pull_requests]
                pr_times_str = ", ".join(pr_times) if pr_times else ""
                
                writer.writerow([
                    activity.user.login,
                    activity.total_prs,
                    "true" if activity.total_prs > 0 else "false",
                    pr_times_str
                ])
        
        logger.info(f"Generated CSV report: {filename}")
        return str(filename)
    
    def _generate_detailed_report(self, activities: list[DailyActivity], report_date: date) -> str:
        """Generate detailed CSV with PR information"""
        filename = self.output_dir / f"pr_report_detailed_{report_date.isoformat()}.csv"
        
        with open(filename, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Usuario",
                "Repositorio",
                "Título PR",
                "Fecha Creación (UTC)",
                "Fecha Creación (Local)",
                "En Horario Laboral"
            ])
            
            for activity in sorted(activities, key=lambda a: a.user.login):
                for pr in activity.pull_requests:
                    writer.writerow([
                        pr.author,
                        pr.repository,
                        pr.title,
                        pr.created_at_utc.strftime("%Y-%m-%d %H:%M:%S"),
                        pr.created_at_local.strftime("%Y-%m-%d %H:%M:%S"),
                        "Sí" if pr.is_in_working_hours else "No"
                    ])
        
        logger.info(f"Generated detailed report: {filename}")
        return str(filename)
    
    def _generate_json_report(self, activities: list[DailyActivity], report_date: date) -> str:
        """Generate JSON report"""
        filename = self.output_dir / f"pr_report_{report_date.isoformat()}.json"
        
        data = {
            "report_date": report_date.isoformat(),
            "total_users": len(activities),
            "activities": []
        }
        
        for activity in sorted(activities, key=lambda a: a.user.login):
            activity_data = {
                "user": activity.user.login,
                "total_prs": activity.total_prs,
                "prs_in_working_hours": activity.prs_in_working_hours,
                "prs_outside_working_hours": activity.prs_outside_working_hours,
                "pull_requests": [
                    {
                        "id": pr.id,
                        "repository": pr.repository,
                        "title": pr.title,
                        "created_at_utc": pr.created_at_utc.isoformat(),
                        "created_at_local": pr.created_at_local.isoformat(),
                        "is_in_working_hours": pr.is_in_working_hours
                    }
                    for pr in activity.pull_requests
                ]
            }
            data["activities"].append(activity_data)
        
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Generated JSON report: {filename}")
        return str(filename)
    
    def generate_summary(self, activities: list[DailyActivity]) -> dict:
        """Generate summary statistics"""
        total_prs = sum(a.total_prs for a in activities)
        total_in_hours = sum(a.prs_in_working_hours for a in activities)
        total_out_hours = sum(a.prs_outside_working_hours for a in activities)
        
        return {
            "total_users": len(activities),
            "total_prs": total_prs,
            "prs_in_working_hours": total_in_hours,
            "prs_outside_working_hours": total_out_hours,
            "percentage_in_hours": (total_in_hours / total_prs * 100) if total_prs > 0 else 0
        }
