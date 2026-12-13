#!/usr/bin/env python3
"""Create auth-service's RSA key pair (RS256): keys/jwt_private.pem + keys/jwt_public.pem.

Run on the auth laptop only (run.sh / run.ps1 do it on the first start).
The private key never leaves that laptop; the other services fetch the
public key from GET /api/auth/public-key/.
"""
import argparse
import os
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="keys", help="output folder (default: keys)")
    parser.add_argument("--force", action="store_true", help="overwrite an existing pair")
    args = parser.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    private_path, public_path = out / "jwt_private.pem", out / "jwt_public.pem"
    if private_path.exists() and not args.force:
        print(f"{private_path} already exists; nothing to do (use --force to replace it)")
        return

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_path.write_bytes(
        key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    )
    public_path.write_bytes(
        key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    )
    try:
        os.chmod(private_path, 0o600)
    except OSError:
        pass  # Windows
    print(f"RSA key pair written to {out.resolve()}")


if __name__ == "__main__":
    main()
