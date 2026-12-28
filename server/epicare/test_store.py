import os
import tempfile
import unittest
from store import Store, validate_diag

class EpiCareStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.now=1_800_000_000
        self.store=Store(os.path.join(self.temp.name,"care.sqlite"),lambda:self.now)
        for d,c in [(1,10),(2,20),(3,10)]:
            self.store.enroll(d,c,{"build":2100,"version":"2.1.0","platform":"fire_tv"})
    def tearDown(self):
        self.temp.cleanup()
    def report(self,device,customer,rid,issue="no_picture",diagnostic=None):
        return self.store.submit_report(device,customer,{"id":rid,"issue":issue,"confirmed":True,"diagnostic":diagnostic or {"error":"decoder"}})
    def test_default_off_and_no_implicit_remote_grants(self):
        snap=self.store.snapshot(1,10)
        self.assertTrue(all(not v for v in snap["flags"].values()))
        self.assertEqual(snap["config"],{})
        with self.assertRaises(ValueError): self.store.enqueue(1,"diagnose",{})
        with self.assertRaises(ValueError): self.report(1,10,"a"*32)
    def test_report_confirmation_and_allowlist(self):
        self.store.set_flag("support",True)
        with self.assertRaises(ValueError):
            self.store.submit_report(1,10,{"id":"a"*32,"issue":"no_picture","confirmed":False,"diagnostic":{}})
        for bad in [{"token":"secret"},{"error":"https://host:123/password"},{"free_mb":True},{"version":"password"},{"url":"https://x"}]:
            with self.assertRaises(ValueError): validate_diag(bad)
        self.assertEqual(self.report(1,10,"a"*32)["status"],"open")
        self.assertEqual(self.report(1,10,"a"*32)["status"],"open")
        with self.assertRaises(ValueError): self.report(2,20,"a"*32)
        with self.assertRaises(ValueError): self.report(1,10,"a"*32,issue="no_audio")
    def test_incident_grouped_and_status_propagated(self):
        self.store.set_flag("support",True)
        self.report(1,10,"a"*32)
        self.report(2,20,"b"*32)
        self.report(3,10,"c"*32)
        groups=self.store.summary()["incidents"]
        self.assertEqual(len(groups),1)
        self.assertEqual(groups[0]["customers"],2)
        self.assertEqual(groups[0]["reports"],3)
        self.store.resolve(groups[0]["id"],"resolved")
        self.assertEqual(self.store.reports(1,10)[0]["status"],"resolved")
        self.assertEqual(self.store.reports(2,20)[0]["status"],"resolved")
    def test_report_rate_limit(self):
        self.store.set_flag("support",True)
        for n in range(12): self.report(1,10,f"{n:032x}")
        with self.assertRaises(ValueError): self.report(1,10,f"{12:032x}")
        self.now+=86401
        self.report(1,10,f"{12:032x}")
    def test_monitoring_opt_in_and_revocation(self):
        self.store.set_flag("monitor",True)
        body={"id":"a"*32,"event":"playback_error","error":"decoder"}
        with self.assertRaises(ValueError): self.store.event(1,10,body)
        self.store.consent(1,10,True)
        self.store.event(1,10,body); self.store.event(1,10,body)
        self.assertEqual(self.store.summary()["events"][0]["n"],1)
        self.store.consent(1,10,False)
        self.assertEqual(self.store.summary()["events"],[])
    def test_config_specificity_rollback_and_not_outside_allowlist(self):
        self.store.set_flag("remote",True)
        for d,c in [(1,10),(2,20),(3,10)]: self.store.permission(d,c,True,"f"*64)
        with self.assertRaises(ValueError): self.store.set_config("global",0,{"senior":True})
        self.store.set_config("global",0,{"senior":True,"smart_stream":True},True)
        self.store.set_config("customer",10,{"senior":False},True)
        old=self.store.set_config("device",1,{"player_profile":"auto"})
        self.store.set_config("device",1,{"player_profile":"compatibility"})
        self.assertEqual(self.store.snapshot(1,10)["config"],{"senior":False,"smart_stream":True,"player_profile":"compatibility"})
        self.assertEqual(self.store.snapshot(2,20)["config"],{"senior":True,"smart_stream":True})
        self.store.rollback_config("device",1,old)
        self.assertEqual(self.store.snapshot(1,10)["config"]["player_profile"],"auto")
        for value in ({"playlist_url":"https://bad"}, {"senior":"true"}, {"player_profile":"shell"}):
            with self.assertRaises(ValueError): self.store.set_config("device",1,value)
        self.store.set_flag("remote",False)
        self.assertEqual(self.store.snapshot(1,10)["config"],{})
    def test_command_is_once_only_device_scoped_and_expiring(self):
        self.store.set_flag("remote",True)
        for d,c in [(1,10),(2,20),(3,10)]: self.store.permission(d,c,True,"f"*64)
        cid=self.store.enqueue(1,"diagnose",{},60)
        self.assertEqual(self.store.pending(2,20),[])
        with self.assertRaises(ValueError): self.store.claim(2,20,cid)
        self.assertEqual(self.store.pending(1,10)[0]["id"],cid)
        self.assertEqual(self.store.claim(1,10,cid)["action"],"diagnose")
        with self.assertRaises(ValueError): self.store.claim(1,10,cid)
        self.store.complete(1,10,cid,"success")
        self.store.complete(1,10,cid,"success")
        with self.assertRaises(ValueError): self.store.complete(1,10,cid,"failed")
        exp=self.store.enqueue(1,"refresh_epg",{},60)
        self.now+=61
        self.assertEqual(self.store.pending(1,10),[])
        with self.assertRaises(ValueError): self.store.claim(1,10,exp)
    def test_not_aus_invalidates_pending_and_claimed(self):
        self.store.set_flag("remote",True)
        for d,c in [(1,10),(2,20),(3,10)]: self.store.permission(d,c,True,"f"*64)
        self.store.set_flag("recovery",True)
        cid=self.store.enqueue(1,"restore_good",{})
        self.store.claim(1,10,cid)
        other=self.store.enqueue(1,"clear_owned_cache",{})
        self.store.set_flag("remote",False)
        self.store.set_flag("remote",True)
        for d,c in [(1,10),(2,20),(3,10)]: self.store.permission(d,c,True,"f"*64)
        self.assertEqual(self.store.pending(1,10),[])
        with self.assertRaises(ValueError): self.store.claim(1,10,other)
        with self.assertRaises(ValueError): self.store.complete(1,10,cid,"success")
    def test_reassignment_and_customer_scope(self):
        self.store.set_flag("remote",True); self.store.set_flag("support",True)
        self.store.permission(1,10,True,"f"*64)
        self.store.set_flag("monitor",True)
        self.store.consent(1,10,True)
        self.store.set_config("device",1,{"senior":True})
        cid=self.store.enqueue(1,"diagnose",{})
        self.report(1,10,"a"*32)
        self.store.enroll(1,30,{"build":2100,"version":"2.1.0","platform":"fire_tv"})
        self.assertEqual(self.store.snapshot(1,30)["config"],{})
        self.assertEqual(self.store.reports(1,30),[])
        self.assertEqual(self.store.pending(1,30),[])
        with self.assertRaises(ValueError): self.store.claim(1,30,cid)
        with self.assertRaises(ValueError): self.store.snapshot(1,10)
        with self.assertRaises(ValueError): self.store.event(1,30,{"id":"b"*32,"event":"app_started","error":"none"})
    def test_arbitrary_command_and_values_rejected(self):
        self.store.set_flag("remote",True)
        for d,c in [(1,10),(2,20),(3,10)]: self.store.permission(d,c,True,"f"*64)
        for action,args in [("shell",{}),("diagnose",{"url":"evil"}),("set_player_profile",{"profile":"fast;rm"})]:
            with self.assertRaises(ValueError): self.store.enqueue(1,action,args)
    def test_remote_requires_local_grant_and_token_binding(self):
        self.store.set_flag("remote",True)
        self.store.set_config("device",1,{"senior":True})
        self.assertEqual(self.store.snapshot(1,10)["config"],{})
        with self.assertRaises(ValueError): self.store.enqueue(1,"diagnose",{})
        self.store.permission(1,10,True,"a"*64)
        self.assertEqual(self.store.snapshot(1,10,"a"*64)["config"],{"senior":True})
        self.assertEqual(self.store.snapshot(1,10,"b"*64)["config"],{})
        cmd=self.store.enqueue(1,"diagnose",{})
        self.assertEqual(self.store.pending(1,10,"b"*64),[])
        with self.assertRaises(ValueError):self.store.claim(1,10,cmd,"b"*64)
        self.store.enroll(1,10,{"build":2100,"version":"2.1.0","platform":"fire_tv"},"b"*64)
        self.assertFalse(self.store.snapshot(1,10,"a"*64)["remote_allowed"])
        self.assertEqual(self.store.pending(1,10,"a"*64),[])
    def test_ack_and_diagnostic_validation(self):
        self.store.set_flag("remote",True);self.store.permission(1,10,True,"a"*64)
        rev=self.store.set_config("device",1,{"senior":True,"smart_stream":True})
        self.assertEqual(self.store.config_ack(1,10,{"revision":rev,"applied":["senior"]},"a"*64)["status"],"partial")
        with self.assertRaises(ValueError):self.store.config_ack(1,10,{"revision":rev-1,"applied":[]})
        with self.assertRaises(ValueError):self.store.config_ack(1,10,{"revision":rev,"applied":["playlist_url"]})
        cid=self.store.enqueue(1,"diagnose",{})
        self.store.claim(1,10,cid,"a"*64)
        with self.assertRaises(ValueError):self.store.complete(1,10,cid,"success","a"*64,{"url":"bad"})
        self.store.complete(1,10,cid,"success","a"*64,{"network":"wifi","build":2100})
        with self.store.tx() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM command_results").fetchone()[0],1)
        self.store.permission(1,10,False,"a"*64)
        self.assertEqual(self.store.pending(1,10),[])
        with self.store.tx() as c:self.assertIsNone(c.execute("SELECT 1 FROM config_ack WHERE device=1").fetchone())
    def test_alert_dedup_and_low_sample_guard(self):
        self.store.set_flag("support",True)
        self.report(1,10,"a"*32);self.report(1,10,"a"*32);self.report(2,20,"b"*32)
        self.assertEqual(self.store.alerts()["unread"],1)
        self.store.acknowledge_alert(self.store.alerts()["recent"][0]["id"])
        self.assertEqual(self.store.alerts()["unread"],0)
        self.store.set_flag("monitor",True)
        self.store.consent(1,10,True);self.store.consent(2,20,True)
        for i in range(2):self.store.event(1,10,{"id":f"{100+i:032x}","event":"playback_error","error":"decoder"})
        self.assertEqual(self.store.alerts()["unread"],0)
        self.store.event(2,20,{"id":"f"*32,"event":"playback_error","error":"decoder"})
        self.assertEqual(self.store.alerts()["unread"],1)
        self.assertEqual(self.store.summary()["clusters"][0]["devices"],2)
        self.store.event(2,20,{"id":"e"*32,"event":"playback_error","error":"decoder"})
        self.assertEqual(self.store.alerts()["unread"],1)
    def test_helper_expiry_revoke_and_no_raw_code_storage(self):
        self.store.set_flag("support",True);self.store.set_flag("trusted_helper",True)
        with self.assertRaises(ValueError):self.store.issue_helper(1,10,"a"*64,False)
        code=self.store.issue_helper(1,10,"a"*64,True)["code"]
        with self.store.tx() as c:self.assertNotEqual(c.execute("SELECT hash FROM helper_codes").fetchone()[0],code)
        scope=self.store.helper_scope(code)
        self.assertEqual(scope,(1,10,"a"*64))
        self.store.use_helper(code,scope,"setup",True)
        with self.assertRaises(ValueError):self.store.use_helper(code,scope,"setup",True)
        code=self.store.issue_helper(1,10,"a"*64,True)["code"]
        self.store.revoke_helper(1,10)
        with self.assertRaises(ValueError):self.store.helper_scope(code)
        code=self.store.issue_helper(1,10,"a"*64,True)["code"]
        self.now+=901
        with self.assertRaises(ValueError):self.store.helper_scope(code)
    def test_monitoring_consent_does_not_follow_new_pairing(self):
        body={"build":2100,"version":"2.1.0","platform":"fire_tv"}
        event={"id":"a"*32,"event":"app_started","error":"none"}
        self.store.set_flag("monitor",True)
        self.store.enroll(1,10,body,"a"*64)
        self.store.consent(1,10,True,"a"*64)
        self.store.event(1,10,event,"a"*64)
        with self.assertRaises(ValueError):self.store.event(1,10,event,"b"*64)
        self.store.enroll(1,10,body,"b"*64)
        self.assertEqual(self.store.summary()["events"],[])
        with self.assertRaises(ValueError):self.store.event(1,10,event,"b"*64)
    def test_recovery_switch_cancels_commands(self):
        self.store.set_flag("remote",True)
        self.store.permission(1,10,True,"f"*64)
        with self.assertRaises(ValueError):self.store.enqueue(1,"restore_good",{})
        self.store.set_flag("recovery",True)
        cid=self.store.enqueue(1,"restore_good",{})
        self.store.set_flag("recovery",False)
        self.assertEqual(self.store.pending(1,10),[])
        with self.assertRaises(ValueError):self.store.claim(1,10,cid)
    def test_retention(self):
        self.store.set_flag("monitor",True);self.store.set_flag("support",True)
        self.store.consent(1,10,True)
        self.store.event(1,10,{"id":"a"*32,"event":"app_started","error":"none"})
        self.report(1,10,"b"*32)
        self.now+=15*86400
        self.store.prune()
        self.assertEqual(self.store.reports(1,10)[0]["status"],"open")
        with self.store.tx() as c: self.assertEqual(c.execute("SELECT COUNT(*) FROM events").fetchone()[0],0)

if __name__=="__main__": unittest.main()
