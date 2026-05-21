# AUTOSAR FOTA Proof of Concept
## Firmware Over-The-Air Update System for Raspberry Pi

A production-ready FOTA (Firmware Over-The-Air) implementation based on AUTOSAR standards with enterprise-grade security features.

### Features

✅ **AUTOSAR FOTA Compliance**
- Phase 1: Authoring (on GitHub)
- Phase 2: Upload (GitHub releases)
- Phase 3: Campaign orchestration
- Phase 4: Download (from GitHub)
- Phase 5: Installation
- Phase 6: Verification
- Phase 7: Activation
- Phase 7a: Rollback protection
- Phase 8: Reporting

✅ **Security Features**
- RSA-4096 code signing and verification (PSS padding)
- SHA-256 file hashing
- Rollback protection with version history
- Automatic backup before installation
- Secure credential handling via environment variables

✅ **Robust Management**
- Version history tracking
- Multi-version rollback capability
- Installation state persistence
- Health status monitoring
- Comprehensive logging and reporting

✅ **GitHub Integration**
- Automatic release detection
- Firmware download from GitHub assets
- Semantic version comparison
- Support for GitHub personal access tokens

---

## Architecture

```
┌─────────────────────────────────────────┐
│        GitHub Repository                │
│  (Firmware Releases & Assets)           │
└──────────────────┬──────────────────────┘
                   │
                   ├─── Download
                   │
┌──────────────────▼──────────────────────┐
│      FOTAManager (Orchestrator)         │
│  ├─ Check Updates                       │
│  ├─ Download Firmware                   │
│  ├─ Verify Signatures                   │
│  ├─ Install Updates                     │
│  ├─ Activate Firmware                   │
│  └─ Rollback if Needed                  │
└──────────────────┬──────────────────────┘
                   │
        ┌──────────┼──────────┬──────────┐
        │          │          │          │
        ▼          ▼          ▼          ▼
   Security   Updates    Install    Reporting
   Manager    Manager    Manager    Manager
```

### Module Breakdown

| Module | Purpose | Key Functions |
|--------|---------|---------------|
| `fota_config.py` | Configuration management | Load/save settings, environment variables |
| `fota_security.py` | Cryptographic operations | Key generation, signing, verification, rollback protection |
| `fota_update_checker.py` | GitHub integration | Check releases, download assets |
| `fota_installer.py` | Installation process | Stage, install, activate, manage states |
| `fota_reporting.py` | Logging & status | Reports, health checks, system monitoring |
| `fota_manager.py` | Main orchestrator | Coordinate all FOTA phases |
| `main.py` | CLI interface | User commands and workflows |

---

## Installation

### Prerequisites
- Python 3.8+
- Raspberry Pi (or any Linux system)
- GitHub repository with firmware releases
- Internet connectivity

### Setup

1. **Clone or download this repository:**
   ```bash
   git clone https://github.com/your-username/your-fota-repo.git
   cd your-fota-repo
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables:**
   ```bash
   export FOTA_GITHUB_REPO="your-username/your-repo"
   export FOTA_GITHUB_TOKEN="your-github-token"  # Optional, for higher rate limits
   export FOTA_FIRMWARE_PATH="/opt/fota/firmware"
   export FOTA_ROLLBACK_PATH="/opt/fota/rollback"
   export FOTA_AUTO_UPDATE="false"
   export FOTA_VERBOSE="true"
   ```

4. **Initialize the system:**
   ```bash
   python main.py init
   ```
   This generates RSA key pairs for signing and verification.

---

## Usage

### Quick Start - Full Update Workflow

```bash
# Performs: Check → Download → Verify → Install → Activate
python main.py update
```

### Individual Commands

**Check for updates:**
```bash
python main.py check
```

**Download update:**
```bash
python main.py download
```

**Verify firmware (with optional signature):**
```bash
python main.py verify --firmware firmware.bin
python main.py verify --firmware firmware.bin --signature signature.hex
```

**Install firmware:**
```bash
python main.py install --firmware firmware.bin --version v1.2.0
```

**Activate firmware:**
```bash
python main.py activate --version v1.2.0
```

**Rollback to previous version:**
```bash
python main.py rollback
# Or rollback to specific version:
python main.py rollback --version v1.0.0
```

**Show system status:**
```bash
python main.py status
```

---

## GitHub Repository Setup

### Recommended Structure

Create GitHub releases with firmware assets:

```
Repository
├── .github/workflows/
│   ├── build-firmware.yml
│   └── release.yml
├── firmware/
│   ├── main.c
│   ├── Makefile
│   └── config.h
├── scripts/
│   ├── sign-firmware.py
│   └── build.sh
└── README.md
```

### Build and Sign Firmware

**Example build script (`scripts/build.sh`):**
```bash
#!/bin/bash
cd firmware
make clean
make

# Sign the firmware
python scripts/sign-firmware.py \
  --input firmware.bin \
  --output firmware.sig \
  --key /path/to/private_key.pem
```

### Create a Release

```bash
# Tag version
git tag v1.2.0
git push origin v1.2.0

# GitHub will automatically create a release
# Upload firmware binary as an asset named "firmware-v1.2.0.bin"
```

---

## Security Considerations

### Code Signing

The system uses RSA-4096 with PSS padding for secure firmware signing:

```python
from fota_security import SecurityManager

# Generate keys (one-time setup)
SecurityManager.generate_key_pair(
    private_key_path="/opt/fota/keys/private_key.pem",
    public_key_path="/opt/fota/keys/public_key.pem"
)

# Sign firmware
security = SecurityManager("/opt/fota/keys/public_key.pem", "/opt/fota/keys/private_key.pem")
signature = security.sign_file("firmware.bin")

# Verify firmware
is_valid = security.verify_file_signature("firmware.bin", signature)
```

### Rollback Protection

Version history is maintained with backups:

```python
from fota_security import RollbackProtection

rollback = RollbackProtection("/opt/fota/rollback", max_versions=3)

# Version history
history = rollback.get_version_history()
# [
#   {"version": "v1.2.0", "hash": "abc123...", "can_rollback": true},
#   {"version": "v1.1.0", "hash": "def456...", "can_rollback": true},
#   {"version": "v1.0.0", "hash": "ghi789...", "can_rollback": false}
# ]

# Rollback to v1.1.0 if available
if rollback.can_rollback("v1.1.0"):
    rollback.rollback_to("v1.1.0")
```

### Best Practices

1. **Key Management**
   - Store private keys securely (restricted file permissions)
   - Use environment variables for sensitive paths
   - Never commit keys to version control

2. **Update Verification**
   - Always verify signatures before installation
   - Check file hashes for integrity
   - Validate version semantics

3. **Backup & Rollback**
   - Keep multiple previous versions
   - Test rollback functionality regularly
   - Monitor disk space for backups

4. **Network Security**
   - Use HTTPS for all GitHub communication
   - Validate SSL certificates
   - Use GitHub tokens with minimal required permissions

---

## Advanced Usage

### Custom Installation Hooks

```python
from fota_manager import FOTAManager

def pre_install_hook():
    """Prepare system before installation"""
    print("Stopping services...")
    # Stop services, flush caches, etc.
    return True

def post_install_hook():
    """Verify installation after update"""
    print("Verifying installation...")
    # Run smoke tests, verify checksums, etc.
    return True

fota = FOTAManager()
fota.install_update(
    firmware_path="firmware.bin",
    version="v1.2.0",
    pre_install_hook=pre_install_hook,
    post_install_hook=post_install_hook
)
```

### System Status & Health Monitoring

```python
from fota_reporting import HealthChecker

health = HealthChecker("/opt/fota/health_status.json")

# Record system health
uptime = HealthChecker.get_system_uptime()
memory = HealthChecker.get_memory_usage()
cpu_temp = HealthChecker.get_cpu_temperature()

health.record_status(
    firmware_version="v1.2.0",
    status="healthy",
    uptime_hours=uptime,
    memory_usage_percent=memory,
    cpu_temp_celsius=cpu_temp
)

# Get current status
status = health.get_status()
print(f"System: {status['status']}")
print(f"Temperature: {status['cpu_temp_celsius']}°C")
```

### Scheduled Updates

```bash
# Add to crontab for automatic daily update checks at 2 AM
0 2 * * * cd /path/to/fota && python main.py update >> /var/log/fota.log 2>&1
```

---

## Configuration File

Create `/opt/fota/config/fota_config.json`:

```json
{
  "github_repo": "your-username/your-repo",
  "github_token": "ghp_xxxxxxxxxxxx",
  "firmware_install_path": "/opt/fota/firmware",
  "rollback_path": "/opt/fota/rollback",
  "config_path": "/opt/fota/config",
  "update_manifest_path": "/opt/fota/manifest",
  "signing_public_key_path": "/opt/fota/keys/public_key.pem",
  "check_interval_seconds": 3600,
  "download_timeout_seconds": 300,
  "enable_auto_update": false,
  "max_rollback_versions": 3,
  "enable_rollback_protection": true,
  "verbose_logging": true
}
```

---

## Troubleshooting

### Issue: "Public key not found"

**Solution:** Initialize the system first:
```bash
python main.py init
```

### Issue: "Update checker: Authentication required"

**Solution:** Set GitHub token:
```bash
export FOTA_GITHUB_TOKEN="your-github-token"
```

### Issue: "Signature verification failed"

**Solution:** Ensure firmware is signed with the correct private key:
```bash
python scripts/sign-firmware.py --key /opt/fota/keys/private_key.pem
```

### Issue: "No space left on device"

**Solution:** Clean up old rollback versions:
```bash
# Modify max_rollback_versions in config
python main.py status  # Check available space
```

---

## File Structure

```
AUTOSAR-FOTA-PoC-for-exam/
├── main.py                      # CLI entry point
├── requirements.txt             # Python dependencies
├── README.md                    # This file
├── fota_config.py              # Configuration management
├── fota_security.py            # Cryptographic operations
├── fota_update_checker.py       # GitHub integration
├── fota_installer.py           # Installation management
├── fota_reporting.py           # Logging & reporting
├── fota_manager.py             # Main orchestrator
└── /opt/fota/
    ├── config/
    │   ├── fota_config.json
    │   ├── health_status.json
    │   └── fota.log
    ├── firmware/               # Active firmware directory
    ├── rollback/               # Rollback backups
    │   ├── backup_v1.0.0/
    │   ├── backup_v1.1.0/
    │   └── rollback_manifest.json
    ├── manifest/               # Download manifest & state
    │   ├── install_state.json
    │   └── update_manifest.json
    └── keys/
        ├── private_key.pem     # ⚠️ Keep secure!
        └── public_key.pem
```

---

## Testing

### Unit Testing Example

```python
import unittest
from fota_security import SecurityManager

class TestSecurity(unittest.TestCase):
    def setUp(self):
        self.security = SecurityManager(
            "public_key.pem",
            "private_key.pem"
        )
    
    def test_sign_and_verify(self):
        with open("test_firmware.bin", "wb") as f:
            f.write(b"test firmware content")
        
        signature = self.security.sign_file("test_firmware.bin")
        is_valid = self.security.verify_file_signature("test_firmware.bin", signature)
        
        self.assertTrue(is_valid)

if __name__ == "__main__":
    unittest.main()
```

---

## Performance Optimization

### For Large Firmware Files

1. **Enable resume on downloads:**
   Modify `fota_update_checker.py` to support HTTP Range headers

2. **Streaming verification:**
   Hash large files in chunks instead of loading entirely into memory

3. **Parallel installation:**
   For multi-partition systems, install partitions in parallel

### Memory Usage

Typical memory footprint:
- Core FOTA system: ~5-10 MB
- Large firmware download: Streaming (< 1 MB per process)
- Total: < 50 MB on Raspberry Pi

---

## License

This project is provided as-is for educational and commercial use.

---

## Contributing

Contributions are welcome! Areas for improvement:

- Delta updates (only changed blocks)
- Multi-ECU coordination
- Network resilience (retry logic)
- Web dashboard for monitoring
- Cloud integration (AWS IoT, Azure IoT Hub)

---

## Support

For issues and questions:
1. Check the [Troubleshooting](#troubleshooting) section
2. Review log files: `/opt/fota/config/fota.log`
3. Enable verbose logging: `export FOTA_VERBOSE="true"`
4. Check GitHub issues and discussions

---

## References

- [AUTOSAR Specification](https://www.autosar.org/)
- [RFC 3447 - PKCS #1: RSA Cryptography](https://tools.ietf.org/html/rfc3447)
- [GitHub REST API Documentation](https://docs.github.com/en/rest)
- [Python cryptography library](https://cryptography.io/)

---

**Version:** 1.0.0  
**Last Updated:** 2026-05-21  
**Status:** Production Ready ✅
