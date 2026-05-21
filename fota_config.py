"""
FOTA Configuration Module
Manages all configuration settings for the FOTA system
"""

import os
import json
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class FOTAConfig:
    """FOTA Configuration dataclass"""
    
    # GitHub configuration
    github_repo: str = "your-username/your-repo"
    github_token: Optional[str] = None  # Set via environment variable
    github_release_tag: str = "latest"
    
    # Local paths
    firmware_install_path: str = "/opt/fota/firmware"
    rollback_path: str = "/opt/fota/rollback"
    config_path: str = "/opt/fota/config"
    update_manifest_path: str = "/opt/fota/manifest"
    
    # Security configuration
    signing_public_key_path: str = "/opt/fota/keys/public_key.pem"
    signing_private_key_path: str = "/opt/fota/keys/private_key.pem"
    enable_signature_verification: bool = True
    
    # Update configuration
    check_interval_seconds: int = 3600  # 1 hour
    download_timeout_seconds: int = 300  # 5 minutes
    enable_auto_update: bool = False
    max_rollback_versions: int = 3
    
    # Feature flags
    enable_rollback_protection: bool = True
    enable_dry_run: bool = True
    verbose_logging: bool = True


class ConfigManager:
    """Manages FOTA configuration"""
    
    def __init__(self, config_file: Optional[str] = None):
        """
        Initialize ConfigManager
        
        Args:
            config_file: Path to configuration JSON file (optional)
        """
        self.config = FOTAConfig()
        self.config_file = config_file or "/opt/fota/config/fota_config.json"
        
        # Override with environment variables
        self._load_from_environment()
        
        # Load from JSON file if exists
        if os.path.exists(self.config_file):
            self._load_from_file()
    
    def _load_from_environment(self) -> None:
        """Load configuration from environment variables"""
        env_mapping = {
            "FOTA_GITHUB_REPO": "github_repo",
            "FOTA_GITHUB_TOKEN": "github_token",
            "FOTA_FIRMWARE_PATH": "firmware_install_path",
            "FOTA_ROLLBACK_PATH": "rollback_path",
            "FOTA_PUBLIC_KEY_PATH": "signing_public_key_path",
            "FOTA_AUTO_UPDATE": "enable_auto_update",
            "FOTA_VERBOSE": "verbose_logging",
        }
        
        for env_var, config_attr in env_mapping.items():
            if env_var in os.environ:
                value = os.environ[env_var]
                # Convert string to appropriate type
                if config_attr.startswith("enable_"):
                    setattr(self.config, config_attr, value.lower() == "true")
                elif config_attr.endswith("_seconds") or config_attr == "max_rollback_versions":
                    setattr(self.config, config_attr, int(value))
                else:
                    setattr(self.config, config_attr, value)
    
    def _load_from_file(self) -> None:
        """Load configuration from JSON file"""
        try:
            with open(self.config_file, 'r') as f:
                config_dict = json.load(f)
                for key, value in config_dict.items():
                    if hasattr(self.config, key):
                        setattr(self.config, key, value)
        except Exception as e:
            print(f"Warning: Could not load config file {self.config_file}: {e}")
    
    def save_to_file(self, filepath: Optional[str] = None) -> None:
        """
        Save current configuration to JSON file
        
        Args:
            filepath: Path to save config (uses default if not specified)
        """
        filepath = filepath or self.config_file
        
        # Ensure directory exists
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
        
        with open(filepath, 'w') as f:
            json.dump(asdict(self.config), f, indent=2)
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value"""
        return getattr(self.config, key, default)
    
    def set(self, key: str, value: Any) -> None:
        """Set configuration value"""
        if hasattr(self.config, key):
            setattr(self.config, key, value)
        else:
            raise KeyError(f"Unknown configuration key: {key}")
    
    def ensure_directories(self) -> None:
        """Ensure all required directories exist"""
        dirs = [
            self.config.firmware_install_path,
            self.config.rollback_path,
            self.config.config_path,
            self.config.update_manifest_path,
            os.path.dirname(self.config.signing_public_key_path),
        ]
        
        for directory in dirs:
            Path(directory).mkdir(parents=True, exist_ok=True)
    
    def __repr__(self) -> str:
        """String representation"""
        return f"ConfigManager({asdict(self.config)})"
