"""
FOTA Update Checker Module
Checks GitHub for available updates and downloads firmware
"""

import os
import json
import requests
from typing import Optional, Dict, Tuple
from urllib.parse import urljoin
from pathlib import Path
from datetime import datetime


class GitHubUpdateChecker:
    """Checks GitHub repository for firmware updates"""
    
    def __init__(self, repo: str, token: Optional[str] = None, timeout: int = 30):
        """
        Initialize GitHubUpdateChecker
        
        Args:
            repo: GitHub repository in format "owner/repo"
            token: GitHub personal access token (optional, for higher rate limits)
            timeout: Request timeout in seconds
        """
        self.repo = repo
        self.token = token
        self.timeout = timeout
        self.base_url = "https://api.github.com"
        self.headers = self._build_headers()
    
    def _build_headers(self) -> Dict[str, str]:
        """Build request headers"""
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "AUTOSAR-FOTA-Client"
        }
        
        if self.token:
            headers["Authorization"] = f"token {self.token}"
        
        return headers
    
    def get_latest_release(self) -> Optional[Dict]:
        """
        Get latest release information from GitHub
        
        Returns:
            Dictionary with release info or None if not found
        """
        try:
            url = f"{self.base_url}/repos/{self.repo}/releases/latest"
            response = requests.get(url, headers=self.headers, timeout=self.timeout)
            response.raise_for_status()
            
            release = response.json()
            
            return {
                "tag_name": release.get("tag_name"),
                "name": release.get("name"),
                "published_at": release.get("published_at"),
                "assets": release.get("assets", []),
                "body": release.get("body", "")
            }
        except requests.RequestException as e:
            print(f"Error fetching latest release: {e}")
            return None
    
    def get_release_by_tag(self, tag: str) -> Optional[Dict]:
        """
        Get release information by tag
        
        Args:
            tag: Release tag/version
            
        Returns:
            Dictionary with release info or None if not found
        """
        try:
            url = f"{self.base_url}/repos/{self.repo}/releases/tags/{tag}"
            response = requests.get(url, headers=self.headers, timeout=self.timeout)
            response.raise_for_status()
            
            release = response.json()
            
            return {
                "tag_name": release.get("tag_name"),
                "name": release.get("name"),
                "published_at": release.get("published_at"),
                "assets": release.get("assets", []),
                "body": release.get("body", "")
            }
        except requests.RequestException as e:
            print(f"Error fetching release {tag}: {e}")
            return None
    
    def list_releases(self, limit: int = 10) -> list:
        """
        List recent releases
        
        Args:
            limit: Number of releases to return
            
        Returns:
            List of release dictionaries
        """
        try:
            url = f"{self.base_url}/repos/{self.repo}/releases"
            params = {"per_page": limit}
            response = requests.get(url, headers=self.headers, params=params, timeout=self.timeout)
            response.raise_for_status()
            
            releases = []
            for release in response.json():
                releases.append({
                    "tag_name": release.get("tag_name"),
                    "name": release.get("name"),
                    "published_at": release.get("published_at"),
                    "assets": release.get("assets", []),
                })
            
            return releases
        except requests.RequestException as e:
            print(f"Error listing releases: {e}")
            return []
    
    def download_asset(self, asset_url: str, output_path: str) -> bool:
        """
        Download a firmware asset
        
        Args:
            asset_url: URL of the asset to download
            output_path: Local path to save the asset
            
        Returns:
            True if download successful
        """
        try:
            # Use GitHub API to get download URL
            response = requests.get(
                asset_url,
                headers=self.headers,
                timeout=self.timeout,
                allow_redirects=True
            )
            response.raise_for_status()
            
            # Ensure output directory exists
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            
            # Save file
            with open(output_path, 'wb') as f:
                f.write(response.content)
            
            print(f"Downloaded asset to {output_path}")
            return True
        except requests.RequestException as e:
            print(f"Error downloading asset: {e}")
            return False
    
    def get_asset_by_name(self, release: Dict, asset_name: str) -> Optional[Dict]:
        """
        Find an asset by name in a release
        
        Args:
            release: Release dictionary from get_latest_release()
            asset_name: Name of the asset to find
            
        Returns:
            Asset dictionary or None if not found
        """
        for asset in release.get("assets", []):
            if asset.get("name") == asset_name:
                return asset
        
        return None


class UpdateManager:
    """Manages update checking and downloading"""
    
    def __init__(self, checker: GitHubUpdateChecker, download_dir: str):
        """
        Initialize UpdateManager
        
        Args:
            checker: GitHubUpdateChecker instance
            download_dir: Directory to download files to
        """
        self.checker = checker
        self.download_dir = download_dir
        self.manifest_file = os.path.join(download_dir, "update_manifest.json")
        
        Path(download_dir).mkdir(parents=True, exist_ok=True)
    
    def check_for_updates(self, current_version: Optional[str] = None) -> Optional[Dict]:
        """
        Check if updates are available
        
        Args:
            current_version: Current installed version (optional)
            
        Returns:
            Update info if available, None otherwise
        """
        latest = self.checker.get_latest_release()
        
        if not latest:
            return None
        
        # If no current version, always return update
        if not current_version:
            return latest
        
        # Compare versions
        if self._is_newer_version(latest["tag_name"], current_version):
            return latest
        
        return None
    
    def download_update(self, release: Dict, firmware_filename: str) -> Tuple[bool, Optional[str]]:
        """
        Download firmware from a release
        
        Args:
            release: Release dictionary
            firmware_filename: Name of the firmware file to download
            
        Returns:
            Tuple of (success, path_to_downloaded_file)
        """
        asset = self.checker.get_asset_by_name(release, firmware_filename)
        
        if not asset:
            print(f"Asset {firmware_filename} not found in release")
            return False, None
        
        output_path = os.path.join(self.download_dir, firmware_filename)
        
        success = self.checker.download_asset(
            asset["url"],
            output_path
        )
        
        if success:
            # Record in manifest
            self._record_download(release["tag_name"], firmware_filename, output_path)
        
        return success, output_path if success else None
    
    def _record_download(self, version: str, filename: str, filepath: str) -> None:
        """Record download in manifest"""
        manifest = {}
        if os.path.exists(self.manifest_file):
            with open(self.manifest_file, 'r') as f:
                manifest = json.load(f)
        
        manifest[version] = {
            "filename": filename,
            "filepath": filepath,
            "downloaded_at": datetime.now().isoformat(),
            "size": os.path.getsize(filepath)
        }
        
        with open(self.manifest_file, 'w') as f:
            json.dump(manifest, f, indent=2)
    
    @staticmethod
    def _is_newer_version(new_version: str, current_version: str) -> bool:
        """
        Compare two version strings (semantic versioning)
        
        Args:
            new_version: New version string (e.g., "v1.2.3")
            current_version: Current version string
            
        Returns:
            True if new_version is newer
        """
        # Remove 'v' prefix if present
        new_v = new_version.lstrip('v').split('.')
        curr_v = current_version.lstrip('v').split('.')
        
        # Convert to integers for comparison
        try:
            for new, curr in zip(new_v, curr_v):
                new_int = int(new.split('-')[0])  # Handle pre-release tags
                curr_int = int(curr.split('-')[0])
                
                if new_int > curr_int:
                    return True
                elif new_int < curr_int:
                    return False
            
            # Same major.minor.patch, check if new has more segments
            return len(new_v) > len(curr_v)
        except (ValueError, IndexError):
            # Fallback to string comparison
            return new_version > current_version
