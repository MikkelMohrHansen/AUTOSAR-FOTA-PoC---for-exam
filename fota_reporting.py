"""
FOTA Reporting Module
Handles status reporting and logging
"""

import json
import os
import logging
from typing import Dict, Any, Optional
from pathlib import Path
from datetime import datetime
from enum import Enum


class ReportStatus(Enum):
    """Report status enumeration"""
    CHECKING = "checking"
    DOWNLOAD_AVAILABLE = "download_available"
    DOWNLOADING = "downloading"
    DOWNLOAD_COMPLETE = "download_complete"
    DOWNLOAD_FAILED = "download_failed"
    VERIFYING = "verifying"
    VERIFICATION_PASSED = "verification_passed"
    VERIFICATION_FAILED = "verification_failed"
    INSTALLING = "installing"
    INSTALLATION_COMPLETE = "installation_complete"
    INSTALLATION_FAILED = "installation_failed"
    ACTIVATED = "activated"
    ROLLED_BACK = "rolled_back"
    ERROR = "error"


class ReportingManager:
    """Manages status reporting and logging"""
    
    def __init__(self, report_dir: str, verbose: bool = True):
        """
        Initialize ReportingManager
        
        Args:
            report_dir: Directory to store reports
            verbose: Enable verbose logging
        """
        self.report_dir = report_dir
        self.verbose = verbose
        self.log_file = os.path.join(report_dir, "fota.log")
        self.report_file = os.path.join(report_dir, "fota_report.json")
        
        Path(report_dir).mkdir(parents=True, exist_ok=True)
        
        # Setup logging
        self._setup_logging()
    
    def _setup_logging(self) -> None:
        """Setup logging configuration"""
        log_format = '%(asctime)s - %(levelname)s - %(message)s'
        level = logging.DEBUG if self.verbose else logging.INFO
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(level)
        console_handler.setFormatter(logging.Formatter(log_format))
        
        # File handler
        file_handler = logging.FileHandler(self.log_file)
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(logging.Formatter(log_format))
        
        # Setup logger
        self.logger = logging.getLogger("FOTA")
        self.logger.setLevel(logging.DEBUG)
        self.logger.addHandler(console_handler)
        self.logger.addHandler(file_handler)
    
    def report(self, status: ReportStatus, message: str, details: Optional[Dict] = None) -> None:
        """
        Generate a status report
        
        Args:
            status: Status of the operation
            message: Status message
            details: Additional details (optional)
        """
        report = {
            "timestamp": datetime.now().isoformat(),
            "status": status.value,
            "message": message,
            "details": details or {}
        }
        
        # Log
        log_level = logging.ERROR if "error" in status.value.lower() or "failed" in status.value.lower() else logging.INFO
        self.logger.log(log_level, f"{status.value}: {message}")
        
        # Save report
        self._append_to_report_file(report)
    
    def _append_to_report_file(self, report: Dict) -> None:
        """Append report to report file"""
        reports = []
        
        if os.path.exists(self.report_file):
            with open(self.report_file, 'r') as f:
                reports = json.load(f)
        
        reports.append(report)
        
        # Keep only last 1000 reports
        reports = reports[-1000:]
        
        with open(self.report_file, 'w') as f:
            json.dump(reports, f, indent=2)
    
    def get_latest_report(self) -> Optional[Dict]:
        """Get the latest report"""
        if os.path.exists(self.report_file):
            with open(self.report_file, 'r') as f:
                reports = json.load(f)
                if reports:
                    return reports[-1]
        
        return None
    
    def get_report_history(self, limit: int = 50) -> list:
        """Get report history"""
        if os.path.exists(self.report_file):
            with open(self.report_file, 'r') as f:
                reports = json.load(f)
                return reports[-limit:]
        
        return []
    
    def export_report(self, filepath: str) -> bool:
        """
        Export current reports to file
        
        Args:
            filepath: Path to export to
            
        Returns:
            True if export successful
        """
        try:
            reports = self.get_report_history(limit=None)
            
            with open(filepath, 'w') as f:
                json.dump(reports, f, indent=2)
            
            self.logger.info(f"Reports exported to {filepath}")
            return True
        except Exception as e:
            self.logger.error(f"Error exporting reports: {e}")
            return False


class HealthChecker:
    """Monitors system health and firmware status"""
    
    def __init__(self, status_file: str):
        """
        Initialize HealthChecker
        
        Args:
            status_file: File to store health status
        """
        self.status_file = status_file
        Path(os.path.dirname(status_file)).mkdir(parents=True, exist_ok=True)
    
    def record_status(self, firmware_version: str, status: str, 
                     uptime_hours: float, memory_usage_percent: float,
                     cpu_temp_celsius: Optional[float] = None) -> None:
        """
        Record system health status
        
        Args:
            firmware_version: Current firmware version
            status: System status (healthy, degraded, error)
            uptime_hours: System uptime in hours
            memory_usage_percent: Memory usage percentage
            cpu_temp_celsius: CPU temperature (optional)
        """
        status_info = {
            "timestamp": datetime.now().isoformat(),
            "firmware_version": firmware_version,
            "status": status,
            "uptime_hours": uptime_hours,
            "memory_usage_percent": memory_usage_percent,
            "cpu_temp_celsius": cpu_temp_celsius
        }
        
        with open(self.status_file, 'w') as f:
            json.dump(status_info, f, indent=2)
    
    def get_status(self) -> Optional[Dict]:
        """Get current system status"""
        if os.path.exists(self.status_file):
            with open(self.status_file, 'r') as f:
                return json.load(f)
        
        return None
    
    @staticmethod
    def get_system_uptime() -> float:
        """Get system uptime in hours"""
        try:
            with open('/proc/uptime', 'r') as f:
                uptime_seconds = float(f.read().split()[0])
                return uptime_seconds / 3600
        except:
            return 0.0
    
    @staticmethod
    def get_memory_usage() -> float:
        """Get memory usage percentage"""
        try:
            with open('/proc/meminfo', 'r') as f:
                lines = f.readlines()
                memtotal = None
                memavailable = None
                
                for line in lines:
                    if line.startswith('MemTotal:'):
                        memtotal = int(line.split()[1])
                    elif line.startswith('MemAvailable:'):
                        memavailable = int(line.split()[1])
                
                if memtotal and memavailable:
                    return ((memtotal - memavailable) / memtotal) * 100
        except:
            pass
        
        return 0.0
    
    @staticmethod
    def get_cpu_temperature() -> Optional[float]:
        """Get CPU temperature in Celsius (Raspberry Pi specific)"""
        try:
            with open('/sys/class/thermal/thermal_zone0/temp', 'r') as f:
                temp_millidegrees = int(f.read().strip())
                return temp_millidegrees / 1000
        except:
            return None
