import copy
import tempfile
import zipfile
from pathlib import Path
import unittest
from verify_mirror import ABIS, BASELINE_SIGNER, approved_signers, native_abis, validate, validate_identity, validate_signers

class ManifestTest(unittest.TestCase):
    def setUp(self):
        self.doc={"version":"1.1.10","versionCode":1110,"apks":{
            abi:{"url":"https://download.epimediahub.com/android/"+abi+".apk",
                 "sha256":"a"*64,"size":12345678} for abi in ABIS}}
    def test_valid(self):
        self.assertEqual(set(validate(self.doc,"1.1.10",1110)),set(ABIS))
    def test_wrong_version(self):
        with self.assertRaises(ValueError): validate(self.doc,"2.0.0",2000)
    def test_missing_abi(self):
        del self.doc["apks"]["armeabi-v7a"]
        with self.assertRaises(ValueError): validate(self.doc,"1.1.10",1110)
    def test_invalid_item(self):
        for key,value in (("url","http://download.epimediahub.com/android/a.apk"),
                          ("url","https://download.epimediahub.com.evil.example/android/a.apk"),
                          ("sha256","x"*64),("size",0),("size",True)):
            doc=copy.deepcopy(self.doc)
            doc["apks"]["universal"][key]=value
            with self.assertRaises(ValueError): validate(doc,"1.1.10",1110)
    def test_invalid_code(self):
        self.doc["versionCode"]="1110"
        with self.assertRaises(ValueError): validate(self.doc,"1.1.10",1110)

class ApkIdentityTest(unittest.TestCase):
    def test_published_package_all_abis(self):
        for abi in ABIS:
            validate_identity("package: name='de.epimediahub.app' versionCode='1110' versionName='1.1.10'","1.1.10",1110,abi)
    def test_reject_old_beta_package(self):
        with self.assertRaises(ValueError):
            validate_identity("package: name='de.epimediahub.app.vpnbeta' versionCode='1110' versionName='1.1.10'","1.1.10",1110,"armeabi-v7a")
    def test_reject_wrong_version_code(self):
        with self.assertRaises(ValueError):
            validate_identity("package: name='de.epimediahub.app' versionCode='1109' versionName='1.1.10'","1.1.10",1110,"arm64-v8a")
    def test_reject_wrong_version_name(self):
        with self.assertRaises(ValueError):
            validate_identity("package: name='de.epimediahub.app' versionCode='1110' versionName='1.1.9'","1.1.10",1110,"universal")

class NativeAbiTest(unittest.TestCase):
    def assert_abis(self, abi, version, code, reported, archived):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"test.apk"
            with zipfile.ZipFile(path,"w") as apk:
                for arch in archived:
                    apk.writestr(f"lib/{arch}/libtest.so",b"fixture")
            return native_abis("native-code: "+" ".join(repr(x) for x in reported),path,abi,version,code)
    def test_exact_published_universal(self):
        arch=["arm64-v8a","armeabi-v7a","x86","x86_64"]
        self.assertEqual(self.assert_abis("universal","1.1.10",1110,arch,arch),sorted(arch))
    def test_published_single_arm_abi(self):
        for arch in ("arm64-v8a","armeabi-v7a"):
            self.assertEqual(self.assert_abis(arch,"1.1.10",1110,[arch],[arch]),[arch])
    def test_reject_missing_or_extra_published_abi(self):
        for arch in (["arm64-v8a","armeabi-v7a","x86"],["arm64-v8a","armeabi-v7a","x86","x86_64","riscv64"]):
            with self.assertRaises(ValueError):
                self.assert_abis("universal","1.1.10",1110,arch,arch)
    def test_reject_badging_zip_disagreement(self):
        with self.assertRaises(ValueError):
            self.assert_abis("armeabi-v7a","1.1.10",1110,["armeabi-v7a"],["arm64-v8a"])
    def test_future_candidate_keeps_arm_only_rule(self):
        arms=["arm64-v8a","armeabi-v7a"]
        self.assertEqual(self.assert_abis("universal","2.0.0",2000,arms,arms),sorted(arms))
        with self.assertRaises(ValueError):
            self.assert_abis("universal","2.0.0",2000,arms+["x86"],arms+["x86"])
    def test_reject_other_abi_in_split(self):
        with self.assertRaises(ValueError):
            self.assert_abis("arm64-v8a","1.1.10",1110,["arm64-v8a","x86"],["arm64-v8a","x86"])

class SigningTest(unittest.TestCase):
    def test_trusted_baseline_fingerprint(self):
        self.assertEqual(approved_signers("1.1.10",1110,[]),[BASELINE_SIGNER])
        validate_signers([{"signers":[BASELINE_SIGNER.upper()]} for _ in ABIS],[BASELINE_SIGNER])
    def test_reject_baseline_fingerprint_override(self):
        with self.assertRaises(ValueError):
            approved_signers("1.1.10",1110,["a"*64])
    def test_reject_other_signer_even_if_all_abis_match(self):
        with self.assertRaises(ValueError):
            validate_signers([{"signers":["a"*64]} for _ in ABIS],[BASELINE_SIGNER])
    def test_reject_inconsistent_signers(self):
        with self.assertRaises(ValueError):
            validate_signers([{"signers":[BASELINE_SIGNER]},{"signers":["a"*64]}],[BASELINE_SIGNER])
    def test_future_release_requires_approved_signer(self):
        with self.assertRaises(ValueError):
            approved_signers("2.0.0",2000,[])
        self.assertEqual(approved_signers("2.0.0",2000,[BASELINE_SIGNER]),[BASELINE_SIGNER])

if __name__=="__main__":
    unittest.main()
