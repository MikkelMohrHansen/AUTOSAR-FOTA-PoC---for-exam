# FOTA Setup Guide for Raspberry Pi

## Prerequisites

- Raspberry Pi 3/4/5 with Raspbian OS
- Python 3.8+
- Internet connectivity
- GitHub account with personal access token

## Step-by-Step Installation

### 1. System Dependencies

```bash
# Update system
sudo apt update
sudo apt upgrade -y

# Install Python and pip
sudo apt install python3 python3-pip python3-dev -y

# Install build tools (for cryptography)
sudo apt install build-essential libssl-dev libffi-dev -y
```

### 2. Create FOTA User (Optional but Recommended)

```bash
# Create dedicated FOTA user
sudo useradd -m -s /bin/bash fota
sudo usermod -aG gpio fota  # If needed for hardware access

# Switch to FOTA user
sudo su - fota
```

### 3. Clone Repository

```bash
cd ~
git clone https://github.com/your-username/AUTOSAR-FOTA-PoC.git
cd AUTOSAR-FOTA-PoC
```

### 4. Install Python Dependencies

```bash
python3 -m pip install --upgrade pip
pip3 install -r requirements.txt
```

### 5. Configure FOTA System

```bash
# Create required directories
sudo mkdir -p /opt/fota/{config,firmware,rollback,manifest,keys}
sudo chown -R fota:fota /opt/fota

# Set up environment variables (add to ~/.bashrc)
cat >> ~/.bashrc << EOF

# FOTA Configuration
export FOTA_GITHUB_REPO="your-username/your-repo"
export FOTA_GITHUB_TOKEN="ghp_your_token_here"
export FOTA_FIRMWARE_PATH="/opt/fota/firmware"
export FOTA_ROLLBACK_PATH="/opt/fota/rollback"
export FOTA_CONFIG_PATH="/opt/fota/config"
export FOTA_AUTO_UPDATE="false"
export FOTA_VERBOSE="true"
EOF

# Reload environment
source ~/.bashrc
```

### 6. Initialize FOTA System

```bash
python3 main.py init
```

Expected output:
```
╔════════════════════════════════════════════════╗
║   AUTOSAR FOTA Proof of Concept               ║
║   Firmware Over-The-Air Update System         ║
║   Raspberry Pi Edition                        ║
╚════════════════════════════════════════════════╝

📋 Initializing FOTA System...
Generating RSA key pair...
Keys generated successfully
✅ FOTA system initialized successfully
```

### 7. Verify Installation

```bash
python3 main.py status
```

---

## GitHub Configuration

### 1. Create GitHub Personal Access Token

1. Go to GitHub Settings → Developer settings → Personal access tokens
2. Click "Generate new token"
3. Select scopes:
   - `public_repo` (for public repositories)
   - `repo` (for private repositories)
4. Generate and copy the token

### 2. Configure Repository

Create a release with firmware:

```bash
# Tag version
git tag v1.0.0
git push origin v1.0.0
```

Create release on GitHub and upload firmware binary as `firmware-v1.0.0.bin`

### 3. Test Connection

```bash
export FOTA_GITHUB_REPO="your-username/your-repo"
export FOTA_GITHUB_TOKEN="your-token"
python3 main.py check
```

---

## Systemd Service Setup (Automatic Updates)

### 1. Create Service File

```bash
sudo tee /etc/systemd/system/fota.service > /dev/null << EOF
[Unit]
Description=AUTOSAR FOTA Update Service
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
User=fota
WorkingDirectory=/home/fota/AUTOSAR-FOTA-PoC
ExecStart=/usr/bin/python3 /home/fota/AUTOSAR-FOTA-PoC/main.py update
StandardOutput=journal
StandardError=journal
Environment="FOTA_GITHUB_REPO=your-username/your-repo"
Environment="FOTA_GITHUB_TOKEN=ghp_your_token"
Environment="FOTA_FIRMWARE_PATH=/opt/fota/firmware"

[Install]
WantedBy=multi-user.target
EOF
```

### 2. Create Timer (Run Daily at 2 AM)

```bash
sudo tee /etc/systemd/system/fota.timer > /dev/null << EOF
[Unit]
Description=AUTOSAR FOTA Update Timer
Requires=fota.service

[Timer]
OnCalendar=daily
OnCalendar=*-*-* 02:00:00
Persistent=true

[Install]
WantedBy=timers.target
EOF
```

### 3. Enable Service

```bash
sudo systemctl daemon-reload
sudo systemctl enable fota.timer
sudo systemctl start fota.timer

# Check status
sudo systemctl status fota.timer
sudo journalctl -u fota.service -f  # Watch logs
```

---

## Testing the System

### Manual Update Test

```bash
# Step 1: Check
python3 main.py check

# Step 2: Full update
python3 main.py update

# Step 3: Verify status
python3 main.py status

# Step 4: Test rollback
python3 main.py rollback
```

### Dry-Run Mode

Create a test configuration:

```bash
cat > /tmp/test_config.json << EOF
{
  "github_repo": "your-username/your-repo",
  "firmware_install_path": "/tmp/test_firmware",
  "rollback_path": "/tmp/test_rollback",
  "enable_dry_run": true,
  "verbose_logging": true
}
EOF

python3 main.py init --config /tmp/test_config.json
```

---

## Monitoring & Logging

### View Logs

```bash
# Real-time logs
tail -f /opt/fota/config/fota.log

# Last 50 lines
tail -n 50 /opt/fota/config/fota.log

# Search for errors
grep ERROR /opt/fota/config/fota.log
```

### Check Health Status

```bash
cat /opt/fota/config/health_status.json

# Output example:
# {
#   "timestamp": "2026-05-21T14:30:00.000000",
#   "firmware_version": "v1.2.0",
#   "status": "healthy",
#   "uptime_hours": 120.5,
#   "memory_usage_percent": 45.2,
#   "cpu_temp_celsius": 52.3
# }
```

### View Update History

```bash
cat /opt/fota/rollback/rollback_manifest.json | python3 -m json.tool
```

---

## Troubleshooting Installation

### Issue: "ModuleNotFoundError: No module named 'cryptography'"

**Solution:**
```bash
pip3 install --upgrade cryptography
```

### Issue: "Permission denied" when accessing `/opt/fota`

**Solution:**
```bash
sudo chown -R fota:fota /opt/fota
sudo chmod 755 /opt/fota
```

### Issue: "Cannot connect to GitHub"

**Solution:**
```bash
# Test internet connectivity
ping github.com

# Test with explicit token
export FOTA_GITHUB_TOKEN="your-token"
python3 -c "from fota_update_checker import GitHubUpdateChecker; 
            checker = GitHubUpdateChecker('your-username/your-repo', 'your-token');
            print(checker.list_releases())"
```

### Issue: "Firmware file not found" during download

**Solution:**
```bash
# Verify asset name matches pattern
# Should be: firmware-v{VERSION}.bin
# Example: firmware-v1.2.0.bin

# Check available assets
python3 -c "
from fota_update_checker import GitHubUpdateChecker
checker = GitHubUpdateChecker('your-username/your-repo', 'your-token')
release = checker.get_latest_release()
for asset in release['assets']:
    print(asset['name'])
"
```

---

## Security Hardening

### File Permissions

```bash
# Restrict private key access
sudo chmod 600 /opt/fota/keys/private_key.pem
sudo chown fota:fota /opt/fota/keys/private_key.pem

# Restrict logs
sudo chmod 600 /opt/fota/config/fota.log
```

### Firewall Rules

```bash
# Allow outbound HTTPS only (if desired)
sudo ufw allow out 443

# Block all other outbound traffic
sudo ufw default outgoing deny
```

### Regular Backups

```bash
#!/bin/bash
# Add to crontab to backup daily
tar -czf /backup/fota-$(date +%Y%m%d).tar.gz /opt/fota/
```

---

## Performance Tuning

### For Slow Internet

Increase timeout in `/opt/fota/config/fota_config.json`:

```json
{
  "download_timeout_seconds": 600,
  "check_interval_seconds": 7200
}
```

### For Limited Storage

Reduce rollback versions:

```json
{
  "max_rollback_versions": 2
}
```

---

## Next Steps

1. ✅ Set up GitHub releases with firmware
2. ✅ Configure automatic daily checks
3. ✅ Test rollback functionality
4. ✅ Monitor logs and health status
5. ✅ Set up backup strategy

---

## Support

For issues:
1. Check `/opt/fota/config/fota.log`
2. Enable verbose logging: `export FOTA_VERBOSE="true"`
3. Check GitHub connectivity
4. Review configuration in `/opt/fota/config/fota_config.json`

---

**Setup Guide Version:** 1.0  
**Last Updated:** 2026-05-21
