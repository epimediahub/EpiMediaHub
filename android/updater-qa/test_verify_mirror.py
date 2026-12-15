import copy
import unittest
from verify_mirror import ABIS, validate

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

if __name__=="__main__":
    unittest.main()
