"""RSA/SHA-256 envelopes usable on Android API 25+ via SHA256withRSA.
An operator-provisioned key is required; do not generate or distribute one
automatically. Private key material never belongs in the application repo.
"""
from __future__ import annotations
import base64
import hashlib
import json
import re
from pathlib import Path
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

def b64(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")

def unb64(value):
    return base64.urlsafe_b64decode(value+"="*((-len(value))%4))

def audience(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

class EnvelopeSigner:
    def __init__(self, private):
        if not isinstance(private, rsa.RSAPrivateKey) or private.key_size<3072:
            raise ValueError("RSA key must be at least 3072 bits")
        self.private=private
        public=private.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        self.public_der_b64=b64(public)
        self.key_id=hashlib.sha256(public).hexdigest()[:32]
    @classmethod
    def load(cls, path):
        p=Path(path)
        # Fail closed for group/world-readable private keys on Linux.
        if p.stat().st_mode & 0o077:
            raise ValueError("unsafe key file permissions")
        return cls(serialization.load_pem_private_key(p.read_bytes(),password=None))
    def sign(self,kind,aud,now,payload,ttl=30):
        if kind not in {"snapshot","commands","claim"}:
            raise ValueError("invalid envelope kind")
        if not isinstance(aud,str) or not re.fullmatch(r"[a-f0-9]{64}",aud): raise ValueError("invalid audience")
        if type(now) is not int or type(ttl) is not int or ttl<1 or ttl>45: raise ValueError("invalid lease")
        data=json.dumps({"v":1,"key_id":self.key_id,"kind":kind,"aud":aud,
                         "issued":now,"expires":now+ttl,"payload":payload},
                        sort_keys=True,separators=(",",":"),ensure_ascii=True).encode("utf-8")
        if len(data)>48*1024: raise ValueError("envelope too large")
        sig=self.private.sign(data,padding.PKCS1v15(),hashes.SHA256())
        return {"body":b64(data),"signature":b64(sig)}
