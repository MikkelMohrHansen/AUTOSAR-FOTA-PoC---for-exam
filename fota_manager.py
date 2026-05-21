"""
FOTA Manager - Main Orchestration Module
Coordinates all FOTA phases: Download, Verify, Installation, Activation, Rollback, Reporting
"""

import os
from typing import Optional, Dict, Callable
from dataclasses import dataclass
from datetime import datetime

from fota_config import ConfigManager
from fota_security import SecurityManager, RollbackProtection
from fota_update_checker import GitHubUpdateChecker, UpdateManager
from fota_installer import InstallationManager, InstallationState
from fota_reporting import ReportingManager, ReportStatus, HealthChecker


@dataclass
class UpdateInfo:
    """Information about an available update"""
    version: str
    release_notes: str
    firmware_filename: str
    is_newer: bool


class FOTAManager:
    """
    Main FOTA Manager - Orchestrates the entire FOTA process
    
    Implements AUTOSAR FOTA phases:
    1. Authoring - Handled externally (on GitHub)
    2. Upload - Handled externally (GitHub release)
    3. Campaign orchestration - Handled by check_for_updates()
    4. Download - Handled by download_update()
    5. Installation - Handled by install_update()
    6. Verification - Integrated in each phase
    7. Activation - Handled by activate_update()
    8. Rollback - Handled by rollback()
    9. Reporting - Handled by reporting manager
    """
    
    def __init__(self, config_file: Optional[str] = None):
        """
        Initialize FOTAManager
        
        Args:
            config_file: Path to configuration file (optional)
        """
        # Configuration
        self.config_manager = ConfigManager(config_file)
        self.config_manager.ensure_directories()
        cfg = self.config_manager.config
        
        # Security
        self.security = SecurityManager(
            cfg.signing_public_key_path,
            cfg.signing_private_key_path
        )
        self.rollback_protection = RollbackProtection(
            cfg.rollback_path,
            cfg.max_rollback_versions
        )
        
        # Update checking
        self.update_checker = GitHubUpdateChecker(
            cfg.github_repo,
            cfg.github_token
        )
        self.update_manager = UpdateManager(
            self.update_checker,
            cfg.update_manifest_path
        )
        
        # Installation
        self.installer = InstallationManager(
            cfg.firmware_install_path,
            cfg.update_manifest_path,
            os.path.join(cfg.update_manifest_path, "install_state.json")
        )
        
        # Reporting
        self.reporter = ReportingManager(
            cfg.config_path,
            cfg.verbose_logging
        )
        self.health_checker = HealthChecker(
            os.path.join(cfg.config_path, "health_status.json")
        )
        
        self.current_version = None
        self.logger = self.reporter.logger
    
    def initialize(self) -> bool:
        """
        Initialize FOTA system (generate keys if needed)
        
        Returns:
            True if initialization successful
        """
        try:
            cfg = self.config_manager.config
            
            # Generate keys if they don't exist
            if not os.path.exists(cfg.signing_public_key_path):
                self.logger.info("Generating RSA key pair...")
                SecurityManager.generate_key_pair(
                    cfg.signing_private_key_path,
                    cfg.signing_public_key_path
                )
                self.logger.info("Keys generated successfully")
                self.reporter.report(
                    ReportStatus.VERIFICATION_PASSED,
                    "RSA key pair generated"
                )
            
            # Load public key
            if not os.path.exists(cfg.signing_public_key_path):
                raise FileNotFoundError("Public key not found")
            
            self.security._load_public_key()
            
            # Check current version
            current = self.rollback_protection.get_current_version()
            self.current_version = current['version'] if current else None
            
            self.logger.info(f"FOTA system initialized. Current version: {self.current_version}")
            self.reporter.report(
                ReportStatus.CHECKING,
                f"FOTA system initialized. Current version: {self.current_version}"
            )
            
            return True
        except Exception as e:
            self.logger.error(f"Initialization failed: {e}")
            self.reporter.report(ReportStatus.ERROR, f"Initialization failed: {e}")
            return False
    
    def check_for_updates(self) -> Optional[UpdateInfo]:
        """
        Check for available updates from GitHub
        
        Returns:
            UpdateInfo if update available, None otherwise
        """
        try:
            self.logger.info("Checking for updates...")
            self.reporter.report(ReportStatus.CHECKING, "Checking for updates from GitHub")
            
            release = self.update_manager.check_for_updates(self.current_version)
            
            if not release:
                self.logger.info("No updates available")
                return None
            
            # Assume firmware filename convention
            firmware_filename = f"firmware-{release['tag_name']}.bin"
            
            update_info = UpdateInfo(
                version=release['tag_name'],
                release_notes=release.get('body', ''),
                firmware_filename=firmware_filename,
                is_newer=True
            )
            
            self.logger.info(f"Update available: {update_info.version}")
            self.reporter.report(
                ReportStatus.DOWNLOAD_AVAILABLE,
                f"Update available: {update_info.version}",
                {"release_notes": update_info.release_notes}
            )
            
            return update_info
        except Exception as e:
            self.logger.error(f"Error checking for updates: {e}")
            self.reporter.report(ReportStatus.ERROR, f"Error checking updates: {e}")
            return None
    
    def download_update(self, update_info: UpdateInfo) -> Optional[str]:
        """
        Download update from GitHub
        
        Args:
            update_info: UpdateInfo object with update details
            
        Returns:
            Path to downloaded firmware or None
        """
        try:
            self.logger.info(f"Downloading update {update_info.version}...")
            self.reporter.report(
                ReportStatus.DOWNLOADING,
                f"Downloading firmware {update_info.version}"
            )
            
            # Get release details
            release = self.update_checker.get_release_by_tag(update_info.version)
            if not release:
                raise RuntimeError(f"Release {update_info.version} not found")
            
            # Download firmware
            success, filepath = self.update_manager.download_update(
                release,
                update_info.firmware_filename
            )
            
            if not success or not filepath:
                raise RuntimeError("Download failed")
            
            self.logger.info(f"Download complete: {filepath}")
            self.reporter.report(
                ReportStatus.DOWNLOAD_COMPLETE,
                f"Download complete: {filepath}"
            )
            
            return filepath
        except Exception as e:
            self.logger.error(f"Error downloading update: {e}")
            self.reporter.report(ReportStatus.DOWNLOAD_FAILED, f"Download failed: {e}")
            return None
    
    def verify_update(self, firmware_path: str, signature: Optional[str] = None) -> bool:
        """
        Verify downloaded firmware
        
        Args:
            firmware_path: Path to firmware to verify
            signature: Signature to verify against (optional)
            
        Returns:
            True if verification passed
        """
        try:
            cfg = self.config_manager.config
            
            if not cfg.enable_signature_verification:
                self.logger.info("Signature verification disabled")
                return True
            
            self.logger.info("Verifying firmware...")
            self.reporter.report(ReportStatus.VERIFYING, "Verifying firmware signature")
            
            # Calculate file hash
            file_hash = SecurityManager.calculate_file_hash(firmware_path)
            self.logger.debug(f"Firmware hash: {file_hash}")
            
            # Verify signature if provided
            if signature:
                if not self.security.verify_file_signature(firmware_path, signature):
                    raise RuntimeError("Signature verification failed")
            
            self.logger.info("Firmware verification passed")
            self.reporter.report(
                ReportStatus.VERIFICATION_PASSED,
                "Firmware verification passed",
                {"hash": file_hash}
            )
            
            return True
        except Exception as e:
            self.logger.error(f"Error verifying firmware: {e}")
            self.reporter.report(ReportStatus.VERIFICATION_FAILED, f"Verification failed: {e}")
            return False
    
    def install_update(self, firmware_path: str, version: str,
                      pre_install_hook: Optional[Callable] = None,
                      post_install_hook: Optional[Callable] = None) -> bool:
        """
        Install firmware update
        
        Args:
            firmware_path: Path to verified firmware
            version: Version identifier
            pre_install_hook: Optional callback before installation
            post_install_hook: Optional callback after installation
            
        Returns:
            True if installation successful
        """
        try:
            cfg = self.config_manager.config
            
            self.logger.info(f"Installing firmware {version}...")
            self.reporter.report(ReportStatus.INSTALLING, f"Installing firmware {version}")
            
            # Stage firmware
            success, staged_path = self.installer.stage_firmware(firmware_path, version)
            if not success:
                raise RuntimeError("Failed to stage firmware")
            
            # Verify staged firmware
            if not self.installer.verify_staged_firmware(staged_path):
                raise RuntimeError("Staged firmware verification failed")
            
            # Create backup for rollback
            current_version = self.rollback_protection.get_current_version()
            if current_version:
                self.logger.info(f"Creating backup of current version {current_version['version']}...")
                self.rollback_protection.create_backup(
                    cfg.firmware_install_path,
                    current_version['version']
                )
            
            # Install firmware
            if not self.installer.install_firmware(staged_path, version, 
                                                  pre_install_hook, post_install_hook):
                raise RuntimeError("Installation failed")
            
            # Calculate hash for rollback protection
            file_hash = SecurityManager.calculate_file_hash(firmware_path)
            self.rollback_protection.record_version(version, file_hash)
            
            self.logger.info(f"Installation complete for version {version}")
            self.reporter.report(
                ReportStatus.INSTALLATION_COMPLETE,
                f"Installation complete for version {version}"
            )
            
            return True
        except Exception as e:
            self.logger.error(f"Error installing firmware: {e}")
            self.reporter.report(ReportStatus.INSTALLATION_FAILED, f"Installation failed: {e}")
            return False
    
    def activate_update(self, version: str) -> bool:
        """
        Activate installed firmware update
        
        Args:
            version: Version identifier
            
        Returns:
            True if activation successful
        """
        try:
            self.logger.info(f"Activating firmware {version}...")
            self.reporter.report(ReportStatus.VERIFYING, f"Activating firmware {version}")
            
            if not self.installer.activate_firmware(version):
                raise RuntimeError("Activation failed")
            
            self.current_version = version
            
            self.logger.info(f"Firmware {version} activated successfully")
            self.reporter.report(
                ReportStatus.ACTIVATED,
                f"Firmware {version} activated successfully"
            )
            
            return True
        except Exception as e:
            self.logger.error(f"Error activating firmware: {e}")
            self.reporter.report(ReportStatus.ERROR, f"Activation failed: {e}")
            return False
    
    def rollback(self, target_version: Optional[str] = None) -> bool:
        """
        Rollback to previous version
        
        Args:
            target_version: Specific version to rollback to (optional)
            
        Returns:
            True if rollback successful
        """
        try:
            cfg = self.config_manager.config
            
            if not cfg.enable_rollback_protection:
                raise RuntimeError("Rollback protection is disabled")
            
            # Get version to rollback to
            if target_version:
                if not self.rollback_protection.can_rollback(target_version):
                    raise RuntimeError(f"Cannot rollback to version {target_version}")
            else:
                # Rollback to most recent previous version
                history = self.rollback_protection.get_version_history()
                if len(history) < 2:
                    raise RuntimeError("No previous version available for rollback")
                target_version = history[1]['version']  # Second most recent is the one to rollback to
            
            self.logger.warning(f"Rolling back to version {target_version}...")
            self.reporter.report(
                ReportStatus.ROLLED_BACK,
                f"Rolling back to version {target_version}"
            )
            
            if not self.installer.rollback():
                raise RuntimeError("Rollback operation failed")
            
            self.current_version = target_version
            
            self.logger.info(f"Rollback to version {target_version} successful")
            self.reporter.report(
                ReportStatus.ROLLED_BACK,
                f"Successfully rolled back to version {target_version}"
            )
            
            return True
        except Exception as e:
            self.logger.error(f"Error during rollback: {e}")
            self.reporter.report(ReportStatus.ERROR, f"Rollback failed: {e}")
            return False
    
    def get_status(self) -> Dict:
        """
        Get comprehensive system status
        
        Returns:
            Dictionary with current status information
        """
        current_ver = self.rollback_protection.get_current_version()
        install_state = self.installer.get_state()
        version_history = self.rollback_protection.get_version_history()
        
        return {
            "current_version": current_ver,
            "installation_state": install_state,
            "version_history": version_history,
            "last_report": self.reporter.get_latest_report(),
            "timestamp": datetime.now().isoformat()
        }
    
    def cleanup(self) -> None:
        """Clean up temporary files and staging area"""
        cfg = self.config_manager.config
        self.installer.cleanup_staging(self.current_version)
        self.logger.info("Cleanup completed")
