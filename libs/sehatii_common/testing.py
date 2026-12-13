"""Test helpers: a throw-away RSA key pair and a token factory.

Used only by the Django tests of the resource services, which verify tokens
with a public key: here the tests sign their own tokens with the matching
private key, exactly like auth-service would.
"""
import time
import uuid

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
TEST_PRIVATE_KEY = _key.private_bytes(
    serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
).decode()
TEST_PUBLIC_KEY = _key.public_key().public_bytes(
    serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
).decode()


def make_token(user_id, role, full_name="Test User", email=None, lifetime=1800):
    now = int(time.time())
    payload = {
        "token_type": "access",
        "exp": now + lifetime,
        "iat": now,
        "jti": uuid.uuid4().hex,
        "user_id": str(user_id),
        "role": role,
        "email": email or f"user{user_id}@test.dz",
        "full_name": full_name,
    }
    return jwt.encode(payload, TEST_PRIVATE_KEY, algorithm="RS256")


def bearer(user_id, role, **kwargs):
    return {"HTTP_AUTHORIZATION": f"Bearer {make_token(user_id, role, **kwargs)}"}
