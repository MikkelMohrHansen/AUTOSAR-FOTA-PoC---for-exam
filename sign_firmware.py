#!/usr/bin/env python3
"""
Firmware Signing Script
Signs firmware binaries with RSA-4096 for secure FOTA updates
"""

import argparse
import os
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from fota_security import SecurityManager


def main():
    parser = argparse.ArgumentParser(
        description="Sign firmware with RSA-4096 private key",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate key pair (one-time setup)
  python sign_firmware.py --generate-keys --private-key private.pem --public-key public.pem
  
  # Sign firmware
  python sign_firmware.py --sign firmware.bin --private-key private.pem --output firmware.sig
  
  # Verify signature
  python sign_firmware.py --verify firmware.bin --signature firmware.sig --public-key public.pem
  
  # Calculate hash
  python sign_firmware.py --hash firmware.bin
        """
    )
    
    parser.add_argument('--generate-keys', action='store_true',
                       help='Generate RSA-4096 key pair')
    parser.add_argument('--private-key', help='Path to private key file')
    parser.add_argument('--public-key', help='Path to public key file')
    
    parser.add_argument('--sign', help='Sign firmware file')
    parser.add_argument('--output', help='Output signature file (default: <firmware>.sig)')
    
    parser.add_argument('--verify', help='Verify firmware signature')
    parser.add_argument('--signature', help='Signature file for verification')
    
    parser.add_argument('--hash', help='Calculate SHA-256 hash of file')
    
    args = parser.parse_args()
    
    # Generate keys
    if args.generate_keys:
        if not args.private_key or not args.public_key:
            print("Error: --private-key and --public-key required for key generation")
            return 1
        
        print("Generating RSA-4096 key pair...")
        SecurityManager.generate_key_pair(args.private_key, args.public_key)
        print(f"✅ Keys generated:")
        print(f"   Private: {args.private_key}")
        print(f"   Public:  {args.public_key}")
        return 0
    
    # Sign firmware
    if args.sign:
        if not args.private_key:
            print("Error: --private-key required for signing")
            return 1
        
        if not os.path.exists(args.sign):
            print(f"Error: Firmware file not found: {args.sign}")
            return 1
        
        if not os.path.exists(args.private_key):
            print(f"Error: Private key not found: {args.private_key}")
            return 1
        
        print(f"Signing firmware: {args.sign}")
        
        security = SecurityManager(None, args.private_key)
        signature = security.sign_file(args.sign)
        
        output_file = args.output or f"{args.sign}.sig"
        with open(output_file, 'w') as f:
            f.write(signature)
        
        print(f"✅ Firmware signed successfully")
        print(f"   Signature: {output_file}")
        print(f"   Size: {len(signature)//2} bytes")
        
        return 0
    
    # Verify firmware
    if args.verify:
        if not args.signature or not args.public_key:
            print("Error: --signature and --public-key required for verification")
            return 1
        
        if not os.path.exists(args.verify):
            print(f"Error: Firmware file not found: {args.verify}")
            return 1
        
        if not os.path.exists(args.signature):
            print(f"Error: Signature file not found: {args.signature}")
            return 1
        
        if not os.path.exists(args.public_key):
            print(f"Error: Public key not found: {args.public_key}")
            return 1
        
        print(f"Verifying firmware: {args.verify}")
        
        with open(args.signature, 'r') as f:
            signature = f.read().strip()
        
        security = SecurityManager(args.public_key)
        is_valid = security.verify_file_signature(args.verify, signature)
        
        if is_valid:
            print("✅ Signature verification PASSED")
            return 0
        else:
            print("❌ Signature verification FAILED")
            return 1
    
    # Calculate hash
    if args.hash:
        if not os.path.exists(args.hash):
            print(f"Error: File not found: {args.hash}")
            return 1
        
        print(f"Calculating SHA-256 hash: {args.hash}")
        
        file_hash = SecurityManager.calculate_file_hash(args.hash, "sha256")
        
        print(f"✅ SHA-256: {file_hash}")
        
        return 0
    
    print("Error: Please specify an action (--generate-keys, --sign, --verify, --hash)")
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
