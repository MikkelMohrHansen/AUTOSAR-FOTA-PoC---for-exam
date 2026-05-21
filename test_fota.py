"""
Unit Tests for FOTA System
Run with: python -m pytest test_fota.py -v
"""

import unittest
import tempfile
import os
import json
import shutil
from pathlib import Path

from fota_config import ConfigManager, FOTAConfig
from fota_security import SecurityManager, RollbackProtection
from fota_reporting import ReportingManager, ReportStatus


class TestConfigManager(unittest.TestCase):
    """Test configuration management"""
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.config_file = os.path.join(self.temp_dir, "config.json")
    
    def tearDown(self):
        shutil.rmtree(self.temp_dir)
    
    def test_default_config(self):
        """Test default configuration"""
        config = ConfigManager()
        self.assertIsNotNone(config.config)
        self.assertEqual(config.config.max_rollback_versions, 3)
    
    def test_save_and_load_config(self):
        """Test saving and loading configuration"""
        config = ConfigManager(self.config_file)
        config.set("github_repo", "test-user/test-repo")
        config.save_to_file()
        
        # Load in new instance
        config2 = ConfigManager(self.config_file)
        self.assertEqual(config2.get("github_repo"), "test-user/test-repo")
    
    def test_environment_variable_override(self):
        """Test environment variable configuration"""
        os.environ["FOTA_GITHUB_REPO"] = "env-user/env-repo"
        
        config = ConfigManager()
        self.assertEqual(config.config.github_repo, "env-user/env-repo")
        
        del os.environ["FOTA_GITHUB_REPO"]


class TestSecurityManager(unittest.TestCase):
    """Test security operations"""
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.private_key_path = os.path.join(self.temp_dir, "private.pem")
        self.public_key_path = os.path.join(self.temp_dir, "public.pem")
        self.test_file = os.path.join(self.temp_dir, "test.bin")
        
        # Create test file
        with open(self.test_file, 'wb') as f:
            f.write(b"test firmware content")
        
        # Generate keys
        SecurityManager.generate_key_pair(self.private_key_path, self.public_key_path)
    
    def tearDown(self):
        shutil.rmtree(self.temp_dir)
    
    def test_key_generation(self):
        """Test RSA key generation"""
        self.assertTrue(os.path.exists(self.private_key_path))
        self.assertTrue(os.path.exists(self.public_key_path))
        
        # Check permissions
        private_perms = oct(os.stat(self.private_key_path).st_mode)[-3:]
        self.assertEqual(private_perms, "600")
    
    def test_file_signing_and_verification(self):
        """Test file signing and verification"""
        security = SecurityManager(self.public_key_path, self.private_key_path)
        
        # Sign
        signature = security.sign_file(self.test_file)
        self.assertIsNotNone(signature)
        self.assertGreater(len(signature), 0)
        
        # Verify
        is_valid = security.verify_file_signature(self.test_file, signature)
        self.assertTrue(is_valid)
    
    def test_invalid_signature_fails(self):
        """Test that invalid signature fails verification"""
        security = SecurityManager(self.public_key_path, self.private_key_path)
        
        # Create invalid signature
        invalid_signature = "00" * 512  # Wrong signature
        
        # Verification should fail
        is_valid = security.verify_file_signature(self.test_file, invalid_signature)
        self.assertFalse(is_valid)
    
    def test_file_hash(self):
        """Test file hashing"""
        hash1 = SecurityManager.calculate_file_hash(self.test_file)
        hash2 = SecurityManager.calculate_file_hash(self.test_file)
        
        # Should be deterministic
        self.assertEqual(hash1, hash2)
        
        # Should be valid SHA-256 (64 hex characters)
        self.assertEqual(len(hash1), 64)


class TestRollbackProtection(unittest.TestCase):
    """Test rollback protection functionality"""
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.rollback_dir = os.path.join(self.temp_dir, "rollback")
        self.backup_file = os.path.join(self.temp_dir, "firmware.bin")
        
        # Create test file
        with open(self.backup_file, 'wb') as f:
            f.write(b"firmware v1.0.0")
        
        self.rollback = RollbackProtection(self.rollback_dir, max_versions=3)
    
    def tearDown(self):
        shutil.rmtree(self.temp_dir)
    
    def test_create_backup(self):
        """Test creating a backup"""
        backup_path = self.rollback.create_backup(self.backup_file, "v1.0.0")
        
        self.assertTrue(os.path.exists(backup_path))
        backup_file = os.path.join(backup_path, "firmware.bin")
        self.assertTrue(os.path.exists(backup_file))
    
    def test_record_version(self):
        """Test recording a version"""
        self.rollback.record_version("v1.0.0", "abc123def456")
        
        history = self.rollback.get_version_history()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]['version'], "v1.0.0")
        self.assertEqual(history[0]['hash'], "abc123def456")
    
    def test_version_history_limit(self):
        """Test that old versions are cleaned up"""
        # Record 5 versions with max 3
        for i in range(5):
            self.rollback.record_version(f"v1.{i}.0", f"hash{i}")
        
        history = self.rollback.get_version_history()
        self.assertEqual(len(history), 3)  # Only 3 most recent
    
    def test_can_rollback(self):
        """Test rollback availability check"""
        self.rollback.create_backup(self.backup_file, "v1.0.0")
        self.rollback.record_version("v1.0.0", "abc123")
        
        self.assertTrue(self.rollback.can_rollback("v1.0.0"))
        self.assertFalse(self.rollback.can_rollback("v2.0.0"))


class TestReportingManager(unittest.TestCase):
    """Test reporting and logging"""
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.reporter = ReportingManager(self.temp_dir, verbose=False)
    
    def tearDown(self):
        shutil.rmtree(self.temp_dir)
    
    def test_report_generation(self):
        """Test report generation"""
        self.reporter.report(
            ReportStatus.CHECKING,
            "Testing report generation",
            {"test": "data"}
        )
        
        latest = self.reporter.get_latest_report()
        self.assertIsNotNone(latest)
        self.assertEqual(latest['status'], 'checking')
        self.assertEqual(latest['message'], 'Testing report generation')
    
    def test_report_history(self):
        """Test report history"""
        for i in range(5):
            self.reporter.report(
                ReportStatus.CHECKING,
                f"Report {i}"
            )
        
        history = self.reporter.get_report_history(limit=3)
        self.assertEqual(len(history), 3)
    
    def test_report_export(self):
        """Test exporting reports"""
        self.reporter.report(ReportStatus.CHECKING, "Export test")
        
        export_file = os.path.join(self.temp_dir, "export.json")
        success = self.reporter.export_report(export_file)
        
        self.assertTrue(success)
        self.assertTrue(os.path.exists(export_file))


class TestVersionComparison(unittest.TestCase):
    """Test semantic version comparison"""
    
    def test_version_comparison(self):
        """Test version comparison logic"""
        from fota_update_checker import UpdateManager
        
        # Test cases: (new_version, current_version, is_newer)
        test_cases = [
            ("v2.0.0", "v1.9.9", True),
            ("v1.1.0", "v1.0.9", True),
            ("v1.0.1", "v1.0.0", True),
            ("v1.0.0", "v1.0.0", False),
            ("v1.0.0", "v1.0.1", False),
            ("v1.0.0", "v2.0.0", False),
        ]
        
        for new, curr, expected in test_cases:
            result = UpdateManager._is_newer_version(new, curr)
            self.assertEqual(result, expected,
                           f"Failed: {new} > {curr} should be {expected}")


def run_tests():
    """Run all tests"""
    unittest.main(argv=[''], verbosity=2, exit=False)


if __name__ == "__main__":
    run_tests()
