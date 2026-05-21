"""
FOTA Security Module
Handles cryptographic signing, verification, and rollback protection
"""

import hashlib
import hmac
import json
import os
from pathlib import Path
from typing import Dict, Tuple, Optional
from datetime import datetime, timedelta
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.backends import default_backend


class SecurityManager:
    """Handles cryptographic operations and security features"""
    
    def __init__(self, public_key_path: str, private_key_path: Optional[str] = None):
        """
        Initialize SecurityManager
        
        Args:
            public_key_path: Path to public key for verification
            private_key_path: Path to private key for signing (optional)
        """
        self.public_key_path = public_key_path
        self.private_key_path = private_key_path
        self._public_key = None
        self._private_key = None
        
        if os.path.exists(public_key_path):
            self._load_public_key()
        
        if private_key_path and os.path.exists(private_key_path):
            self._load_private_key()
    
    @staticmethod
    def generate_key_pair(private_key_path: str, public_key_path: str) -> None:
        """
        Generate RSA key pair for signing
        
        Args:
            private_key_path: Path to save private key
            public_key_path: Path to save public key
        """
        # Generate private key
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=4096,
            backend=default_backend()
        )
        
        # Ensure directories exist
        Path(private_key_path).parent.mkdir(parents=True, exist_ok=True)
        Path(public_key_path).parent.mkdir(parents=True, exist_ok=True)
        
        # Save private key
        with open(private_key_path, 'wb') as f:
            f.write(private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption()
            ))
        
        # Set permissions on private key
        os.chmod(private_key_path, 0o600)
        
        # Save public key
        public_key = private_key.public_key()
        with open(public_key_path, 'wb') as f:
            f.write(public_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo
            ))
    
    def _load_public_key(self) -> None:
        """Load public key from file"""
        with open(self.public_key_path, 'rb') as f:
            self._public_key = serialization.load_pem_public_key(
                f.read(),
                backend=default_backend()
            )
    
    def _load_private_key(self) -> None:
        """Load private key from file"""
        with open(self.private_key_path, 'rb') as f:
            self._private_key = serialization.load_pem_private_key(
                f.read(),
                password=None,
                backend=default_backend()
            )
    
    @staticmethod
    def calculate_file_hash(filepath: str, algorithm: str = "sha256") -> str:
        """
        Calculate hash of a file
        
        Args:
            filepath: Path to file
            algorithm: Hash algorithm to use (sha256, sha512, etc.)
            
        Returns:
            Hex string of the hash
        """
        hash_func = hashlib.new(algorithm)
        
        with open(filepath, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b''):
                hash_func.update(chunk)
        
        return hash_func.hexdigest()
    
    def sign_file(self, filepath: str) -> str:
        """
        Sign a file with private key
        
        Args:
            filepath: Path to file to sign
            
        Returns:
            Signature as hex string
            
        Raises:
            ValueError: If private key not loaded
        """
        if not self._private_key:
            raise ValueError("Private key not loaded")
        
        with open(filepath, 'rb') as f:
            file_data = f.read()
        
        signature = self._private_key.sign(
            file_data,
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.MAX_LENGTH
            ),
            hashes.SHA256()
        )
        
        return signature.hex()
    
    def verify_file_signature(self, filepath: str, signature_hex: str) -> bool:
        """
        Verify file signature with public key
        
        Args:
            filepath: Path to file to verify
            signature_hex: Signature as hex string
            
        Returns:
            True if signature is valid
            
        Raises:
            ValueError: If public key not loaded
        """
        if not self._public_key:
            raise ValueError("Public key not loaded")
        
        with open(filepath, 'rb') as f:
            file_data = f.read()
        
        try:
            self._public_key.verify(
                bytes.fromhex(signature_hex),
                file_data,
                padding.PSS(
                    mgf=padding.MGF1(hashes.SHA256()),
                    salt_length=padding.PSS.MAX_LENGTH
                ),
                hashes.SHA256()
            )
            return True
        except Exception:
            return False


class RollbackProtection:
    """Manages rollback protection and version history"""
    
    def __init__(self, rollback_dir: str, max_versions: int = 3):
        """
        Initialize RollbackProtection
        
        Args:
            rollback_dir: Directory to store rollback information
            max_versions: Maximum number of previous versions to keep
        """
        self.rollback_dir = rollback_dir
        self.max_versions = max_versions
        self.manifest_file = os.path.join(rollback_dir, "rollback_manifest.json")
        
        Path(rollback_dir).mkdir(parents=True, exist_ok=True)
    
    def create_backup(self, source_path: str, version: str) -> str:
        """
        Create a backup of current version
        
        Args:
            source_path: Path to firmware to backup
            version: Version identifier
            
        Returns:
            Path to backup directory
        """
        backup_dir = os.path.join(self.rollback_dir, f"backup_{version}")
        Path(backup_dir).mkdir(parents=True, exist_ok=True)
        
        # Copy file
        import shutil
        if os.path.isfile(source_path):
            shutil.copy2(source_path, backup_dir)
        else:
            shutil.copytree(source_path, os.path.join(backup_dir, "firmware"), dirs_exist_ok=True)
        
        return backup_dir
    
    def record_version(self, version: str, hash_value: str, timestamp: Optional[str] = None) -> None:
        """
        Record a version in the manifest
        
        Args:
            version: Version identifier
            hash_value: Hash of the version
            timestamp: Timestamp (uses current time if not provided)
        """
        manifest = self._load_manifest()
        
        timestamp = timestamp or datetime.now().isoformat()
        
        manifest[version] = {
            "hash": hash_value,
            "timestamp": timestamp,
            "backup_dir": os.path.join(self.rollback_dir, f"backup_{version}")
        }
        
        # Clean up old versions
        self._cleanup_old_versions(manifest)
        
        # Save manifest
        self._save_manifest(manifest)
    
    def _load_manifest(self) -> Dict:
        """Load version manifest"""
        if os.path.exists(self.manifest_file):
            with open(self.manifest_file, 'r') as f:
                return json.load(f)
        return {}
    
    def _save_manifest(self, manifest: Dict) -> None:
        """Save version manifest"""
        with open(self.manifest_file, 'w') as f:
            json.dump(manifest, f, indent=2)
    
    def _cleanup_old_versions(self, manifest: Dict) -> None:
        """Remove old backups beyond max_versions"""
        import shutil
        
        # Sort by timestamp
        versions = sorted(
            manifest.items(),
            key=lambda x: x[1]['timestamp'],
            reverse=True
        )
        
        # Remove old versions
        for version, info in versions[self.max_versions:]:
            backup_dir = info.get('backup_dir')
            if backup_dir and os.path.exists(backup_dir):
                shutil.rmtree(backup_dir)
            del manifest[version]
    
    def can_rollback(self, target_version: str) -> bool:
        """
        Check if rollback is possible for a version
        
        Args:
            target_version: Version to rollback to
            
        Returns:
            True if rollback is possible
        """
        manifest = self._load_manifest()
        
        if target_version not in manifest:
            return False
        
        backup_dir = manifest[target_version].get('backup_dir')
        return os.path.exists(backup_dir) if backup_dir else False
    
    def get_current_version(self) -> Optional[Dict]:
        """Get information about current version"""
        manifest = self._load_manifest()
        if not manifest:
            return None
        
        # Most recent version is current
        latest = sorted(
            manifest.items(),
            key=lambda x: x[1]['timestamp'],
            reverse=True
        )[0]
        
        return {
            "version": latest[0],
            "hash": latest[1]['hash'],
            "timestamp": latest[1]['timestamp']
        }
    
    def get_version_history(self) -> list:
        """Get list of all recorded versions"""
        manifest = self._load_manifest()
        
        versions = []
        for version, info in sorted(
            manifest.items(),
            key=lambda x: x[1]['timestamp'],
            reverse=True
        ):
            versions.append({
                "version": version,
                "hash": info['hash'],
                "timestamp": info['timestamp'],
                "can_rollback": os.path.exists(info.get('backup_dir', ''))
            })
        
        return versions
