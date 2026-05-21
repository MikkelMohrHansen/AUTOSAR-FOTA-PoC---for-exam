"""
AUTOSAR FOTA Proof of Concept - Main Entry Point
Demonstrates the complete FOTA workflow
"""

import argparse
import sys
import os
from typing import Optional

from fota_manager import FOTAManager
from fota_security import SecurityManager
from fota_reporting import ReportStatus


def print_header() -> None:
    """Print ASCII art header"""
    print("""
    ╔════════════════════════════════════════════════╗
    ║   AUTOSAR FOTA Proof of Concept               ║
    ║   Firmware Over-The-Air Update System         ║
    ║   Raspberry Pi Edition                        ║
    ╚════════════════════════════════════════════════╝
    """)


def print_status(fota: FOTAManager) -> None:
    """Print current system status"""
    status = fota.get_status()
    
    print("\n" + "="*60)
    print("SYSTEM STATUS")
    print("="*60)
    
    if status['current_version']:
        print(f"Current Version: {status['current_version']['version']}")
        print(f"  Version Hash: {status['current_version']['hash'][:16]}...")
        print(f"  Timestamp: {status['current_version']['timestamp']}")
    else:
        print("Current Version: None (First install)")
    
    print(f"\nInstallation State: {status['installation_state']['state']}")
    
    if status['version_history']:
        print(f"\nVersion History ({len(status['version_history'])} versions):")
        for i, ver in enumerate(status['version_history'][:5], 1):
            rollback_status = "✓ Rollback available" if ver['can_rollback'] else "✗ No rollback"
            print(f"  {i}. {ver['version']} - {rollback_status}")
            print(f"     {ver['timestamp'][:10]}")
    
    if status['last_report']:
        print(f"\nLast Report: {status['last_report']['status']}")
        print(f"  Message: {status['last_report']['message']}")
    
    print("="*60 + "\n")


def command_init(args) -> int:
    """Initialize FOTA system"""
    print("\n📋 Initializing FOTA System...")
    
    fota = FOTAManager(args.config)
    if fota.initialize():
        print("✅ FOTA system initialized successfully")
        print_status(fota)
        return 0
    else:
        print("❌ FOTA initialization failed")
        return 1


def command_check(args) -> int:
    """Check for available updates"""
    print("\n🔍 Checking for Updates...")
    
    fota = FOTAManager(args.config)
    if not fota.initialize():
        print("❌ Failed to initialize FOTA")
        return 1
    
    update_info = fota.check_for_updates()
    
    if update_info:
        print(f"\n✅ Update Available!")
        print(f"   Version: {update_info.version}")
        print(f"   Release Notes:\n{update_info.release_notes}")
        print("\n   Run: python main.py download to download the update")
        return 0
    else:
        print("✅ System is up to date")
        return 0


def command_download(args) -> int:
    """Download available update"""
    print("\n⬇️  Downloading Update...")
    
    fota = FOTAManager(args.config)
    if not fota.initialize():
        print("❌ Failed to initialize FOTA")
        return 1
    
    # Check for updates
    update_info = fota.check_for_updates()
    if not update_info:
        print("❌ No updates available")
        return 1
    
    # Download
    firmware_path = fota.download_update(update_info)
    if firmware_path:
        print(f"✅ Download successful: {firmware_path}")
        return 0
    else:
        print("❌ Download failed")
        return 1


def command_verify(args) -> int:
    """Verify downloaded firmware"""
    print("\n🔐 Verifying Firmware...")
    
    if not args.firmware:
        print("❌ Please specify firmware file with --firmware")
        return 1
    
    if not os.path.exists(args.firmware):
        print(f"❌ Firmware file not found: {args.firmware}")
        return 1
    
    fota = FOTAManager(args.config)
    if not fota.initialize():
        print("❌ Failed to initialize FOTA")
        return 1
    
    signature = args.signature if args.signature else None
    
    if fota.verify_update(args.firmware, signature):
        print("✅ Firmware verification passed")
        return 0
    else:
        print("❌ Firmware verification failed")
        return 1


def command_install(args) -> int:
    """Install firmware update"""
    print("\n⚙️  Installing Firmware...")
    
    if not args.firmware:
        print("❌ Please specify firmware file with --firmware")
        return 1
    
    if not args.version:
        print("❌ Please specify version with --version")
        return 1
    
    if not os.path.exists(args.firmware):
        print(f"❌ Firmware file not found: {args.firmware}")
        return 1
    
    fota = FOTAManager(args.config)
    if not fota.initialize():
        print("❌ Failed to initialize FOTA")
        return 1
    
    # Verify first
    if not fota.verify_update(args.firmware):
        print("❌ Firmware verification failed, aborting installation")
        return 1
    
    # Install
    if fota.install_update(args.firmware, args.version):
        print(f"✅ Firmware {args.version} installed successfully")
        return 0
    else:
        print("❌ Installation failed")
        return 1


def command_activate(args) -> int:
    """Activate installed firmware"""
    print("\n✨ Activating Firmware...")
    
    if not args.version:
        print("❌ Please specify version with --version")
        return 1
    
    fota = FOTAManager(args.config)
    if not fota.initialize():
        print("❌ Failed to initialize FOTA")
        return 1
    
    if fota.activate_update(args.version):
        print(f"✅ Firmware {args.version} activated successfully")
        print_status(fota)
        return 0
    else:
        print("❌ Activation failed")
        return 1


def command_rollback(args) -> int:
    """Rollback to previous version"""
    print("\n⏮️  Rolling Back...")
    
    fota = FOTAManager(args.config)
    if not fota.initialize():
        print("❌ Failed to initialize FOTA")
        return 1
    
    target_version = args.version if args.version else None
    
    if fota.rollback(target_version):
        version = target_version or "previous"
        print(f"✅ Successfully rolled back to {version} version")
        print_status(fota)
        return 0
    else:
        print("❌ Rollback failed")
        return 1


def command_status(args) -> int:
    """Show system status"""
    fota = FOTAManager(args.config)
    if not fota.initialize():
        print("❌ Failed to initialize FOTA")
        return 1
    
    print_status(fota)
    return 0


def command_full_update(args) -> int:
    """Perform complete update workflow: Check -> Download -> Verify -> Install -> Activate"""
    print("\n🚀 Starting Full Update Workflow...")
    
    fota = FOTAManager(args.config)
    if not fota.initialize():
        print("❌ Failed to initialize FOTA")
        return 1
    
    print_status(fota)
    
    # Step 1: Check for updates
    print("\n[1/4] Checking for updates...")
    update_info = fota.check_for_updates()
    if not update_info:
        print("✅ System is up to date")
        return 0
    
    print(f"✅ Update available: {update_info.version}")
    
    # Step 2: Download
    print(f"\n[2/4] Downloading {update_info.version}...")
    firmware_path = fota.download_update(update_info)
    if not firmware_path:
        print("❌ Download failed")
        return 1
    
    print(f"✅ Download complete")
    
    # Step 3: Verify
    print(f"\n[3/4] Verifying firmware...")
    if not fota.verify_update(firmware_path):
        print("❌ Verification failed")
        return 1
    
    print(f"✅ Verification passed")
    
    # Step 4: Install
    print(f"\n[4/4] Installing firmware...")
    if not fota.install_update(firmware_path, update_info.version):
        print("❌ Installation failed")
        return 1
    
    print(f"✅ Installation complete")
    
    # Activate
    print(f"\nActivating {update_info.version}...")
    if not fota.activate_update(update_info.version):
        print("❌ Activation failed")
        return 1
    
    print(f"\n✅ Update workflow complete!")
    print(f"🎉 Successfully updated to {update_info.version}")
    
    print_status(fota)
    
    # Cleanup
    fota.cleanup()
    
    return 0


def main():
    """Main entry point"""
    print_header()
    
    parser = argparse.ArgumentParser(
        description="AUTOSAR FOTA Update System for Raspberry Pi",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Initialize system (generates keys if needed)
  python main.py init
  
  # Check for updates from GitHub
  python main.py check
  
  # Check -> Download -> Verify -> Install -> Activate (full workflow)
  python main.py update
  
  # Manual workflow
  python main.py download
  python main.py verify --firmware firmware.bin --signature signature.hex
  python main.py install --firmware firmware.bin --version v1.2.0
  python main.py activate --version v1.2.0
  
  # Rollback to previous version
  python main.py rollback
  
  # Show status
  python main.py status
  
  # Configure repository
  export FOTA_GITHUB_REPO="your-username/your-repo"
  export FOTA_GITHUB_TOKEN="github-token-here"
  python main.py update
        """
    )
    
    parser.add_argument('command', 
                       choices=['init', 'check', 'download', 'verify', 'install', 
                               'activate', 'rollback', 'status', 'update'],
                       help='Command to execute')
    
    parser.add_argument('--config', help='Path to config file', default=None)
    parser.add_argument('--firmware', help='Path to firmware file', default=None)
    parser.add_argument('--signature', help='Firmware signature (hex)', default=None)
    parser.add_argument('--version', help='Firmware version', default=None)
    
    args = parser.parse_args()
    
    # Command mapping
    commands = {
        'init': command_init,
        'check': command_check,
        'download': command_download,
        'verify': command_verify,
        'install': command_install,
        'activate': command_activate,
        'rollback': command_rollback,
        'status': command_status,
        'update': command_full_update,
    }
    
    try:
        return commands[args.command](args)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
