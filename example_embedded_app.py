"""
Example Integration: Using FOTA in an Embedded Application
Demonstrates how to integrate the FOTA system with your main application
"""

import time
import threading
import json
import os
from typing import Optional, Callable
from datetime import datetime, timedelta

from fota_manager import FOTAManager
from fota_reporting import HealthChecker


class EmbeddedApplication:
    """
    Example embedded application that integrates FOTA updates
    """
    
    def __init__(self, config_file: Optional[str] = None):
        """Initialize application with FOTA support"""
        self.fota = FOTAManager(config_file)
        self.health_checker = HealthChecker(
            "/opt/fota/config/health_status.json"
        )
        self.logger = self.fota.logger
        
        self.running = True
        self.current_version = "v1.0.0"  # Initial version
        self.last_update_check = None
        self.update_available = False
    
    def initialize(self) -> bool:
        """Initialize application and FOTA system"""
        self.logger.info("Initializing embedded application...")
        
        if not self.fota.initialize():
            self.logger.error("FOTA initialization failed")
            return False
        
        self.logger.info("Application initialized successfully")
        return True
    
    def main_application_logic(self) -> None:
        """
        Main application logic (replace with your actual logic)
        This runs in the main thread
        """
        self.logger.info("Starting main application...")
        
        counter = 0
        while self.running:
            try:
                # Simulate application work
                counter += 1
                
                if counter % 100 == 0:
                    self.logger.debug(f"Application tick: {counter}")
                
                # Record health status every minute
                if counter % 60 == 0:
                    self._record_health_status()
                
                # Short sleep to prevent busy waiting
                time.sleep(1)
            
            except Exception as e:
                self.logger.error(f"Error in main loop: {e}")
                time.sleep(5)
    
    def update_check_thread(self, check_interval: int = 3600) -> None:
        """
        Periodically check for updates (runs in separate thread)
        
        Args:
            check_interval: Check interval in seconds (default: 1 hour)
        """
        self.logger.info(f"Update checker started (interval: {check_interval}s)")
        
        while self.running:
            try:
                # Wait for next check
                time.sleep(check_interval)
                
                if not self.running:
                    break
                
                self.logger.info("Checking for updates...")
                
                # Check for updates
                update_info = self.fota.check_for_updates()
                
                if update_info:
                    self.logger.warning(f"Update available: {update_info.version}")
                    self.update_available = True
                    self.last_update_check = datetime.now()
                    
                    # Option 1: Auto-download and prepare
                    self._prepare_update(update_info)
                else:
                    self.logger.debug("No updates available")
                    self.last_update_check = datetime.now()
            
            except Exception as e:
                self.logger.error(f"Error in update checker: {e}")
                time.sleep(300)  # Wait 5 minutes before retrying
    
    def _prepare_update(self, update_info) -> None:
        """
        Prepare update by downloading and verifying (but not installing yet)
        
        Args:
            update_info: UpdateInfo object from check_for_updates()
        """
        try:
            self.logger.info(f"Preparing update {update_info.version}...")
            
            # Download firmware
            firmware_path = self.fota.download_update(update_info)
            if not firmware_path:
                self.logger.error("Failed to download update")
                return
            
            # Verify firmware
            if not self.fota.verify_update(firmware_path):
                self.logger.error("Failed to verify update")
                return
            
            self.logger.info(f"Update {update_info.version} prepared and verified")
            
            # Schedule installation at next maintenance window
            # (e.g., off-peak hours, when system is idle)
            self.logger.info("Update ready. Install at next maintenance window.")
        
        except Exception as e:
            self.logger.error(f"Error preparing update: {e}")
    
    def request_update_installation(self, update_version: Optional[str] = None) -> bool:
        """
        Request immediate update installation
        Should be called from main thread during safe maintenance window
        
        Args:
            update_version: Version to install (if prepared earlier)
            
        Returns:
            True if installation successful
        """
        try:
            self.logger.info("Update installation requested...")
            
            # Pre-installation hook: prepare system
            self._pre_installation_hook()
            
            # Install if prepared, otherwise check and download first
            # This would need to match with prepared firmware path
            
            self.logger.info("Update installation completed")
            
            # Post-installation hook: verify and restart
            return self._post_installation_hook()
        
        except Exception as e:
            self.logger.error(f"Error installing update: {e}")
            return False
    
    def _pre_installation_hook(self) -> bool:
        """
        Pre-installation hook: prepare system before update
        Override this in your application
        """
        self.logger.info("Running pre-installation tasks...")
        
        try:
            # Stop non-critical services
            self.logger.debug("Stopping background services...")
            
            # Flush caches
            self.logger.debug("Flushing system caches...")
            
            # Save application state
            self.logger.debug("Saving application state...")
            
            return True
        except Exception as e:
            self.logger.error(f"Pre-installation failed: {e}")
            return False
    
    def _post_installation_hook(self) -> bool:
        """
        Post-installation hook: verify and activate after update
        Override this in your application
        """
        self.logger.info("Running post-installation tasks...")
        
        try:
            # Verify new firmware is functional
            self.logger.debug("Verifying firmware functionality...")
            
            # Run smoke tests
            if not self._run_smoke_tests():
                self.logger.error("Smoke tests failed - triggering rollback")
                return False
            
            # Restore application state
            self.logger.debug("Restoring application state...")
            
            return True
        except Exception as e:
            self.logger.error(f"Post-installation failed: {e}")
            return False
    
    def _run_smoke_tests(self) -> bool:
        """
        Run basic functionality tests after update
        Override this in your application
        """
        self.logger.info("Running smoke tests...")
        
        try:
            # Example tests
            # - Check critical services are running
            # - Verify memory/disk space
            # - Test basic I/O operations
            # - Validate configuration
            
            self.logger.debug("Testing GPIO...")
            self.logger.debug("Testing I2C...")
            self.logger.debug("Testing storage...")
            
            return True
        except Exception as e:
            self.logger.error(f"Smoke test failed: {e}")
            return False
    
    def request_rollback(self, target_version: Optional[str] = None) -> bool:
        """
        Request rollback to previous version
        Should only be called if current version has critical issues
        
        Args:
            target_version: Specific version to rollback to (optional)
            
        Returns:
            True if rollback successful
        """
        self.logger.warning("ROLLBACK REQUESTED")
        
        try:
            # Stop application gracefully
            self.logger.info("Stopping application for rollback...")
            self._pre_rollback_hook()
            
            # Perform rollback
            if not self.fota.rollback(target_version):
                self.logger.error("Rollback failed")
                return False
            
            self.logger.info("Rollback completed - restarting...")
            
            # Restart application
            self._trigger_restart()
            
            return True
        except Exception as e:
            self.logger.error(f"Error during rollback: {e}")
            return False
    
    def _pre_rollback_hook(self) -> None:
        """Pre-rollback operations"""
        self.logger.info("Preparing for rollback...")
        # Save state, stop services, etc.
    
    def _trigger_restart(self) -> None:
        """
        Trigger system restart (implement based on your platform)
        """
        self.logger.warning("System restart triggered")
        # For Raspberry Pi: os.system("sudo reboot")
        # For testing: self.running = False
    
    def _record_health_status(self) -> None:
        """Record system health information"""
        try:
            uptime = HealthChecker.get_system_uptime()
            memory = HealthChecker.get_memory_usage()
            cpu_temp = HealthChecker.get_cpu_temperature()
            
            self.health_checker.record_status(
                firmware_version=self.current_version,
                status="healthy",
                uptime_hours=uptime,
                memory_usage_percent=memory,
                cpu_temp_celsius=cpu_temp
            )
        except Exception as e:
            self.logger.debug(f"Error recording health: {e}")
    
    def get_status(self) -> dict:
        """Get application and FOTA status"""
        fota_status = self.fota.get_status()
        
        return {
            "application_version": self.current_version,
            "update_available": self.update_available,
            "last_update_check": self.last_update_check.isoformat() if self.last_update_check else None,
            "fota_status": fota_status,
            "running": self.running
        }
    
    def stop(self) -> None:
        """Stop application gracefully"""
        self.logger.info("Stopping application...")
        self.running = False


def run_application():
    """
    Example: Run embedded application with FOTA support
    """
    
    # Create application
    app = EmbeddedApplication()
    
    # Initialize
    if not app.initialize():
        print("Failed to initialize application")
        return 1
    
    # Start update checker thread
    update_thread = threading.Thread(
        target=app.update_check_thread,
        args=(3600,),  # Check every hour
        daemon=True
    )
    update_thread.start()
    
    try:
        # Run main application
        app.main_application_logic()
    
    except KeyboardInterrupt:
        print("\nShutting down...")
        app.stop()
    
    finally:
        # Wait for threads
        update_thread.join(timeout=5)
        
        # Print final status
        status = app.get_status()
        print(f"\nFinal status: {json.dumps(status, indent=2)}")


if __name__ == "__main__":
    # To use this example:
    # 1. Configure environment variables:
    #    export FOTA_GITHUB_REPO="your-username/your-repo"
    #    export FOTA_GITHUB_TOKEN="your-token"
    # 
    # 2. Initialize FOTA system:
    #    python main.py init
    # 
    # 3. Run this example:
    #    python example_embedded_app.py
    
    run_application()
