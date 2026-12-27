import json
import os
import tempfile
import unittest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from signatures import EnvelopeSigner,audience,unb64

class SignaturesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key=rsa.generate_private_key(public_exponent=65537,key_size=3072)
        cls.signer=EnvelopeSigner(cls.key)
    def test_signature_covers_audience_kind_expiry_and_payload(self):
        token="test-device-random-token"
        envelope=self.signer.sign("claim",audience(token),1800000000,{"id":"a"*32,"action":"diagnose"})
        body=unb64(envelope["body"])
        signature=unb64(envelope["signature"])
        self.key.public_key().verify(signature,body,padding.PKCS1v15(),hashes.SHA256())
        obj=json.loads(body)
        self.assertEqual(obj["aud"],audience(token))
        self.assertNotIn(token,body.decode())
        self.assertEqual(obj["expires"]-obj["issued"],30)
        self.assertEqual(obj["kind"],"claim")
        for field,value in [("aud",audience("different")),("expires",1800000100),("kind","snapshot"),("payload",{"action":"shell"})]:
            changed=dict(obj);changed[field]=value
            with self.assertRaises(InvalidSignature):
                self.key.public_key().verify(signature,json.dumps(changed,sort_keys=True,separators=(",",":")).encode(),padding.PKCS1v15(),hashes.SHA256())
    def test_bad_key_kind_ttl_rejected(self):
        with self.assertRaises(ValueError): EnvelopeSigner(rsa.generate_private_key(public_exponent=65537,key_size=2048))
        for kind,ttl in [("shell",30),("claim",60),("claim",0)]:
            with self.assertRaises(ValueError): self.signer.sign(kind,"a"*64,1800000000,{},ttl)
        with self.assertRaises(ValueError): self.signer.sign("claim","raw-token",1800000000,{})
    def test_unsafe_key_permissions_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            p=os.path.join(d,"rsa.pem")
            with open(p,"wb") as w:
                w.write(self.key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
            os.chmod(p,0o644)
            with self.assertRaises(ValueError): EnvelopeSigner.load(p)
            os.chmod(p,0o600)
            self.assertEqual(EnvelopeSigner.load(p).key_id,self.signer.key_id)
if __name__=="__main__": unittest.main()
