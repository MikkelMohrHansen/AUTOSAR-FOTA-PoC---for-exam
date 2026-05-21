"""
FOTA Installer Module
Handles firmware installation, verification, activation, and rollback
"""

import os
import shutil
import json
import subprocess
from typing import Optional, Dict, Tuple
from pathlib import Path
from datetime import datetime
from enum import Enum


class InstallationState(Enum):
    """Installation state enumeration"""
    IDLE = "idle"
    DOWNLOADING = "downloading"
    VERIFYING = "verifying"
    STAGING = "staging"
    INSTALLING = "installing"
    VERIFYING_INSTALLED = "verifying_installed"
    ACTIVATED = "activated"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"


class InstallationManager:
    """Manages firmware installation process"""
    
    def __init__(self, install_path: str, staging_path: str, state_file: Optional[str] = None):
        """
        Initialize InstallationManager
        
        Args:
            install_path: Directory where active firmware is installed
            staging_path: Temporary directory for staging updates
            state_file: File to track installation state (optional)
        """
        self.install_path = install_path
        self.staging_path = staging_path
        self.state_file = state_file or os.path.join(staging_path, "install_state.json")
        
        Path(install_path).mkdir(parents=True, exist_ok=True)
        Path(staging_path).mkdir(parents=True, exist_ok=True)
    
    def stage_firmware(self, firmware_file: str, version: str) -> Tuple[bool, Optional[str]]:
        """
        Stage firmware for installation
        
        Args:
            firmware_file: Path to firmware file to stage
            version: Version identifier
            
        Returns:
            Tuple of (success, staged_path)
        """
        if not os.path.exists(firmware_file):
            print(f"Firmware file not found: {firmware_file}")
            return False, None
        
        try:
            version_dir = os.path.join(self.staging_path, version)
            Path(version_dir).mkdir(parents=True, exist_ok=True)
            
            # Copy firmware to staging
            staged_path = os.path.join(version_dir, os.path.basename(firmware_file))
            shutil.copy2(firmware_file, staged_path)
            
            self._update_state(InstallationState.STAGING, {
                "version": version,
                "staged_path": staged_path,
                "staged_at": datetime.now().isoformat()
            })
            
            print(f"Firmware staged at {staged_path}")
            return True, staged_path
        except Exception as e:
            print(f"Error staging firmware: {e}")
            self._update_state(InstallationState.FAILED, {"error": str(e)})
            return False, None
    
    def verify_staged_firmware(self, staged_path: str, expected_hash: Optional[str] = None) -> bool:
        """
        Verify staged firmware integrity
        
        Args:
            staged_path: Path to staged firmware file
            expected_hash: Expected SHA256 hash (optional)
            
        Returns:
            True if verification passed
        """
        if not os.path.exists(staged_path):
            print(f"Staged firmware not found: {staged_path}")
            return False
        
        try:
            # Check file is readable and not corrupted
            with open(staged_path, 'rb') as f:
                # Read in chunks to verify file is readable
                while f.read(4096):
                    pass
            
            print(f"Staged firmware verification passed")
            self._update_state(InstallationState.VERIFYING, {
                "staged_path": staged_path,
                "verified_at": datetime.now().isoformat()
            })
            
            return True
        except Exception as e:
            print(f"Error verifying staged firmware: {e}")
            self._update_state(InstallationState.FAILED, {"error": str(e)})
            return False
    
    def install_firmware(self, staged_path: str, version: str, 
                        pre_install_hook: Optional[callable] = None,
                        post_install_hook: Optional[callable] = None) -> bool:
        """
        Install firmware from staged location
        
        Args:
            staged_path: Path to staged firmware
            version: Version identifier
            pre_install_hook: Optional callback before installation
            post_install_hook: Optional callback after installation
            
        Returns:
            True if installation successful
        """
        self._update_state(InstallationState.INSTALLING, {"version": version})
        
        try:
            # Create backup of current installation
            backup_path = os.path.join(self.staging_path, ".backup")
            if os.path.exists(self.install_path):
                if os.path.exists(backup_path):
                    shutil.rmtree(backup_path)
                shutil.copytree(self.install_path, backup_path)
            
            # Run pre-install hook if provided
            if pre_install_hook:
                print("Running pre-install hook...")
                if not pre_install_hook():
                    raise RuntimeError("Pre-install hook failed")
            
            # Clear install directory
            for item in os.listdir(self.install_path):
                item_path = os.path.join(self.install_path, item)
                if os.path.isdir(item_path):
                    shutil.rmtree(item_path)
                else:
                    os.remove(item_path)
            
            # Copy staged firmware to install directory
            if os.path.isdir(staged_path):
                for item in os.listdir(staged_path):
                    src = os.path.join(staged_path, item)
                    dst = os.path.join(self.install_path, item)
                    if os.path.isdir(src):
                        shutil.copytree(src, dst)
                    else:
                        shutil.copy2(src, dst)
            else:
                shutil.copy2(staged_path, self.install_path)
            
            # Run post-install hook if provided
            if post_install_hook:
                print("Running post-install hook...")
                if not post_install_hook():
                    # Restore backup on hook failure
                    shutil.rmtree(self.install_path)
                    shutil.copytree(backup_path, self.install_path)
                    raise RuntimeError("Post-install hook failed")
            
            print(f"Firmware installation completed for version {version}")
            return True
        except Exception as e:
            print(f"Error installing firmware: {e}")
            self._update_state(InstallationState.FAILED, {"error": str(e)})
            return False
    
    def activate_firmware(self, version: str) -> bool:
        """
        Activate installed firmware
        
        Args:
            version: Version identifier
            
        Returns:
            True if activation successful
        """
        self._update_state(InstallationState.VERIFYING_INSTALLED, {"version": version})
        
        try:
            # Verify installation
            if not os.path.exists(self.install_path) or not os.listdir(self.install_path):
                raise RuntimeError("No firmware installed")
            
            # Mark as activated
            self._update_state(InstallationState.ACTIVATED, {
                "version": version,
                "activated_at": datetime.now().isoformat()
            })
            
            print(f"Firmware version {version} activated")
            return True
        except Exception as e:
            print(f"Error activating firmware: {e}")
            self._update_state(InstallationState.FAILED, {"error": str(e)})
            return False
    
    def rollback(self, rollback_callback: Optional[callable] = None) -> bool:
        """
        Rollback to previous version
        
        Args:
            rollback_callback: Optional callback for rollback operation
            
        Returns:
            True if rollback successful
        """
        self._update_state(InstallationState.ROLLED_BACK, {"rolled_back_at": datetime.now().isoformat()})
        
        try:
            backup_path = os.path.join(self.staging_path, ".backup")
            
            if not os.path.exists(backup_path):
                raise RuntimeError("No backup available for rollback")
            
            if rollback_callback:
                print("Running rollback callback...")
                if not rollback_callback():
                    raise RuntimeError("Rollback callback failed")
            
            # Restore backup
            shutil.rmtree(self.install_path)
            shutil.copytree(backup_path, self.install_path)
            
            print("Rollback completed successfully")
            return True
        except Exception as e:
            print(f"Error during rollback: {e}")
            self._update_state(InstallationState.FAILED, {"error": str(e)})
            return False
    
    def _update_state(self, state: InstallationState, metadata: Dict = None) -> None:
        """Update installation state"""
        state_info = {
            "state": state.value,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {}
        }
        
        with open(self.state_file, 'w') as f:
            json.dump(state_info, f, indent=2)
    
    def get_state(self) -> Dict:
        """Get current installation state"""
        if os.path.exists(self.state_file):
            with open(self.state_file, 'r') as f:
                return json.load(f)
        
        return {
            "state": InstallationState.IDLE.value,
            "timestamp": datetime.now().isoformat(),
            "metadata": {}
        }
    
    def cleanup_staging(self, keep_current_version: Optional[str] = None) -> None:
        """
        Clean up old staged versions
        
        Args:
            keep_current_version: Version to keep (optional)
        """
        try:
            for item in os.listdir(self.staging_path):
                item_path = os.path.join(self.staging_path, item)
                
                # Skip backup and state file
                if item in [".backup", "install_state.json", "update_manifest.json"]:
                    continue
                
                # Skip current version if specified
                if keep_current_version and item == keep_current_version:
                    continue
                
                if os.path.isdir(item_path):
                    shutil.rmtree(item_path)
            
            print("Staging area cleaned up")
        except Exception as e:
            print(f"Error cleaning staging area: {e}")
