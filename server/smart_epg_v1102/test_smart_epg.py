import unittest
from smart_epg import resolve,parse,stamp,MAX_AGE,xmltv_bytes
from unittest.mock import patch
import gzip, io, smart_epg
class Tests(unittest.TestCase):
    def setUp(self):
        self.now=2000000000
        self.nxt=dict(title="WWE NXT",start=self.now-60,end=self.now+300,description="")
        self.feed=dict(fetched=self.now,authoritative=True,independence="official",events=[self.nxt])
        self.snapshot=dict(generated=self.now,aliases={"prosieben maxx":"pro7maxx","pro7maxx.de":"pro7maxx"},stations={"pro7maxx":dict(id="pro7maxx",feeds={"a":self.feed})})
    def lookup(self):return resolve(self.snapshot,"pro7maxx.de","ProSieben MAXX",self.now)
    def test_external_replacement(self):
        self.assertEqual("verified",self.lookup()["status"])
        self.assertEqual("WWE NXT",self.lookup()["events"][0]["title"])
    def test_conflict(self):
        self.snapshot["stations"]["pro7maxx"]["feeds"]["b"]={**self.feed,"events":[{**self.nxt,"title":"Alien: Romulus"}]}
        self.assertEqual("conflict",self.lookup()["status"])
    def test_no_guessing(self):self.assertEqual("unmapped",resolve(self.snapshot,"","ProSieben",self.now)["status"])
    def test_stale(self):self.assertEqual("unavailable",resolve(self.snapshot,"pro7maxx.de","",self.now+MAX_AGE+1)["status"])
    def test_independent_sources(self):
        self.feed["authoritative"]=False
        self.snapshot["stations"]["pro7maxx"]["feeds"]["b"]=dict(self.feed)
        self.assertEqual("unverified",self.lookup()["status"])
        self.snapshot["stations"]["pro7maxx"]["feeds"]["b"]["independence"]="other"
        self.assertEqual("verified",self.lookup()["status"])
    def test_timezone(self):
        self.assertEqual(stamp("20261214120000 +0100"),stamp("20261214110000 +0000"))
        with self.assertRaises(ValueError):stamp("20261214120000")
    def test_parse(self):
        now=stamp("20261214120000 +0000")
        xml=b'<tv><programme channel="a" start="20261214110000 +0000" stop="20261214130000 +0000"><title>WWE NXT</title></programme><programme channel="b" start="20261214110000 +0000" stop="20261214130000 +0000"><title>Alien: Romulus</title></programme></tv>'
        self.assertEqual(["WWE NXT"],[e["title"] for e in parse(xml,{"a"},now)["a"]])
    def test_allowed_xmltv_dtd(self):
        for d in (b'<!DOCTYPE tv>',b'<!DOCTYPE tv SYSTEM "xmltv.dtd">',b"<!DOCTYPE tv SYSTEM 'https://example.invalid/xmltv.dtd'>"):
            self.assertEqual({"a":[]},parse(d+b'<tv/>',{"a"},self.now))
    def test_forbidden_declarations(self):
        for raw in (b'<!DOCTYPE html><html/>',b'<!DOCTYPE tv [<!ENTITY x "x">]><tv/>',b'<!DOCTYPE tv SYSTEM "x" [ ]><tv/>',b'<!DOCTYPE tv><!DOCTYPE tv><tv/>',b'<html/>',b'\x00<tv/>'):
            with self.subTest(raw=raw):
                with self.assertRaises((ValueError,smart_epg.ET.ParseError)):
                    parse(raw,{"a"},self.now)
    def test_decompressed_limit(self):
        class Response(io.BytesIO):
            def geturl(self):return "https://example.invalid/feed"
        with patch.object(smart_epg,"LIMIT",1024),patch.object(smart_epg.urllib.request,"urlopen",return_value=Response(gzip.compress(b"x"*2048))):
            with self.assertRaisesRegex(ValueError,"Decompressed"):
                smart_epg.fetch("https://example.invalid/feed")
    def test_private_mode_separate(self):
        self.snapshot["family_test"]=True
        self.feed.update(authoritative=False,independence="",test_provider="a")
        self.snapshot["stations"]["pro7maxx"]["feeds"]["b"]={**self.feed,"test_provider":"b"}
        self.assertEqual("unavailable",self.lookup()["status"])
        r=resolve(self.snapshot,"pro7maxx.de","",self.now,True)
        self.assertEqual("verified",r["status"])
        self.assertTrue(r["source"].startswith("family-test:"))
        self.snapshot["stations"]["pro7maxx"]["feeds"]["b"]["test_provider"]="a"
        self.assertEqual("unverified",resolve(self.snapshot,"pro7maxx.de","",self.now,True)["status"])
    def test_private_conflict(self):
        self.snapshot["family_test"]=True
        self.feed["test_provider"]="a"
        self.snapshot["stations"]["pro7maxx"]["feeds"]["b"]={**self.feed,"test_provider":"b","events":[{**self.nxt,"title":"Wrong film"}]}
        self.assertEqual("conflict",resolve(self.snapshot,"pro7maxx.de","",self.now,True)["status"])
    def test_public_provider_agreement_explicit(self):
        self.feed.update(authoritative=False,independence="",comparison_provider="a")
        other={**self.feed,"comparison_provider":"b"}
        self.snapshot["stations"]["pro7maxx"]["feeds"]["b"]=other
        self.assertEqual("unverified",self.lookup()["status"])
        self.snapshot["provider_agreement"]=True
        self.assertEqual("provider-agreement",self.lookup()["verification"])
        other["comparison_provider"]="a"
        self.assertEqual("unverified",self.lookup()["status"])
    def test_public_common_window(self):
        self.snapshot["provider_agreement"]=True
        self.feed.update(authoritative=False,independence="",comparison_provider="a")
        event={**self.nxt,"start":self.now-10,"end":self.now+250}
        self.snapshot["stations"]["pro7maxx"]["feeds"]["b"]={**self.feed,"comparison_provider":"b","events":[event]}
        r=self.lookup()
        self.assertEqual((event["start"],event["end"]),(r["events"][0]["start"],r["events"][0]["end"]))
        self.assertEqual(event["end"],r["expires"])
        event["title"]="Wrong film"
        self.assertEqual("conflict",self.lookup()["status"])
if __name__=="__main__":unittest.main()
