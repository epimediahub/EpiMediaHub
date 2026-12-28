"""Run against the repository's existing Store, not a production database."""
import contextlib, hashlib, os, pathlib, sqlite3, sys, tempfile, types, unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"server"))
sys.path.insert(0,os.environ.get("EPICARE_STORE_DIR","server/epicare"))
from store import Store
from intelligence import Intelligence, POLICY_KEYS, digest_host

class TestIntelligence(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.now=1800000000
        self.seq=0
        self.store=Store(pathlib.Path(self.temp.name)/"care.db",lambda:self.now)
        self.path=pathlib.Path(self.temp.name)/"provisioning.db"
        self.routes={3:(10,21),4:(11,22),5:(10,21)}
        class Support:
            def _route(_,c,con,device):
                customer,reseller=self.routes.get(device,(None,None))
                return types.SimpleNamespace(customer=customer,reseller=reseller)
        self.intel=Intelligence(self.store,self.db,Support())
        with self.db() as c:
            c.execute("CREATE TABLE customers(id INTEGER PRIMARY KEY,config_json TEXT)")
            c.execute("CREATE TABLE customer_playlists(customer_id INTEGER,config_json TEXT)")
            for customer in (10,11):
                c.execute("INSERT INTO customers VALUES(?,?)",(customer,'{"xtream_server":"https://provider.example/"}'))
        for device,(customer,_) in self.routes.items():
            self.enroll(device,customer)
        self.store.set_flag("monitor",True)
        self.store.set_flag("self_heal",True)
        self.store.set_flag("support",True)
        for device,(customer,_) in self.routes.items():self.store.consent(device,customer,True,self.aud(device))
        self.flags(enabled=True,refresh_vod=True,auto_escalate=True)

    @contextlib.contextmanager
    def db(self):
        c=sqlite3.connect(self.path)
        c.row_factory=sqlite3.Row
        try:
            yield c
            c.commit()
        finally:c.close()

    def aud(self,device):return hashlib.sha256(str(device).encode()).hexdigest()
    def enroll(self,device,customer,aud=None):
        self.store.enroll(device,customer,{"build":2104,"version":"2.1.4","platform":"fire_tv"},aud or self.aud(device))
    def flags(self,**flags):self.intel.set_policy({k:flags.get(k,False) for k in POLICY_KEYS})
    def ident(self):
        self.seq+=1
        return f"{self.seq:032x}"
    def event(self,device,episode,stage,problem="vod",action="refresh_vod",provider="",event_id=None,aud=None):
        body=dict(id=event_id or self.ident(),episode=episode,stage=stage,problem=problem,action=action,provider=provider)
        return self.intel.ingest(device,self.routes[device][0],aud or self.aud(device),body)
    def row(self):return self.intel.view()["rows"][0]
    def test_real_postcondition_and_idempotence(self):
        episode=self.ident()
        with self.assertRaises(ValueError):self.event(3,episode,"verified")
        self.event(3,episode,"detected")
        with self.assertRaises(ValueError):self.event(3,episode,"verified")
        self.event(3,episode,"started")
        eid=self.ident()
        self.event(3,episode,"applied",event_id=eid)
        self.assertTrue(self.event(3,episode,"applied",event_id=eid)["duplicate"])
        self.assertEqual(self.intel.view()["stats"]["verified"],0)
        self.event(3,episode,"verified")
        self.assertEqual(self.intel.view()["stats"]["verified"],1)
        self.assertEqual(self.row()["status"],"verified")
    def test_scope_and_current_owner(self):
        episode=self.ident()
        self.event(3,episode,"detected")
        with self.assertRaises(ValueError):self.event(4,episode,"started")
        self.assertEqual(len(self.intel.view(21)["rows"]),1)
        self.assertEqual(len(self.intel.view(22)["rows"]),0)
        self.routes[3]=(10,22)
        self.assertEqual(len(self.intel.view(21)["rows"]),0)
        self.assertEqual(len(self.intel.view(22)["rows"]),1)
        self.routes[3]=(99,22)
        self.assertEqual(len(self.intel.view()["rows"]),0)
    def test_explicit_escalation_consent(self):
        episode=self.ident()
        self.event(3,episode,"detected")
        self.event(3,episode,"unresolved")
        self.assertEqual(self.intel.view()["stats"]["escalated"],0)
        self.assertEqual(self.store.reports(3,10),[])
        self.intel.consent(3,10,self.aud(3),True)
        episode=self.ident()
        self.event(3,episode,"detected");self.event(3,episode,"unresolved")
        self.assertEqual(self.intel.view()["stats"]["escalated"],1)
        auto=self.store.reports(3,10)
        self.assertEqual(len(auto),1)
        self.assertEqual(auto[0]["issue"],"vod_unavailable")
        self.event(3,episode,"recovered")
        self.assertEqual(self.intel.view()["stats"]["escalated"],0)
        self.assertEqual(self.store.reports(3,10)[0]["status"],"resolved")
        self.intel.consent(3,10,self.aud(3),False)
        self.assertFalse(self.intel.policy(3,10,self.aud(3))["auto_escalate"])
    def test_provider_correlation_not_device_count(self):
        provider=digest_host("https://provider.example/path")
        def p(device,episode,status,host=provider):return self.event(device,episode,status,"provider","none",host)
        e1,e2,e3=self.ident(),self.ident(),self.ident()
        p(3,e1,"detected");p(5,e2,"detected")
        self.assertEqual(self.intel.view()["incidents"],[])
        p(4,e3,"detected")
        self.assertEqual(self.intel.view()["incidents"][0]["status"],"suspected")
        self.assertEqual(self.intel.view(21)["incidents"],[])
        p(3,e1,"recovered");p(5,e2,"recovered");p(4,e3,"recovered")
        self.assertEqual(self.intel.view()["incidents"][0]["status"],"observed_recovery")
    def test_policy_fail_closed(self):
        self.flags()
        self.assertFalse(self.intel.policy(3,10,self.aud(3))["enabled"])
        with self.assertRaises(ValueError):self.event(3,self.ident(),"detected")
        self.flags(enabled=True)
        episode=self.ident();self.event(3,episode,"detected")
        with self.assertRaises(ValueError):self.event(3,episode,"started")
        with self.assertRaises(ValueError):self.event(3,self.ident(),"detected",aud="0"*64)
        self.store.consent(3,10,False,self.aud(3))
        with self.assertRaises(ValueError):self.event(3,self.ident(),"detected")
    def test_recovery_does_not_close_manual_report(self):
        manual=self.ident()
        self.store.submit_report(3,10,{"id":manual,"issue":"vod_unavailable","confirmed":True,"diagnostic":{}})
        self.intel.consent(3,10,self.aud(3),True)
        episode=self.ident()
        self.event(3,episode,"detected");self.event(3,episode,"unresolved")
        self.event(3,episode,"recovered")
        reports={r["id"]:r["status"] for r in self.store.reports(3,10)}
        self.assertEqual(reports[manual],"open")
        self.assertEqual(list(reports.values()).count("resolved"),1)
    def test_pairing_replacement_invalidates_grant(self):
        self.intel.consent(3,10,self.aud(3),True)
        new_aud="b"*64
        self.enroll(3,10,new_aud)
        self.store.consent(3,10,True,new_aud)
        self.assertFalse(self.intel.policy(3,10,new_aud)["auto_escalate"])
        with self.assertRaises(ValueError):self.event(3,self.ident(),"detected")
    def test_unknown_provider_not_correlated(self):
        for d in (3,4):
            self.event(d,self.ident(),"detected","provider","none","9"*64)
        self.assertEqual(self.intel.view()["incidents"],[])
    def test_all_repair_actions_and_retry_network(self):
        from intelligence import PROBLEMS, ACTION_KEYS
        self.flags(enabled=True,**{a:True for a in ACTION_KEYS})
        for problem,actions in PROBLEMS.items():
            action=next((a for a in actions if a!="none"),None)
            if action is None:continue
            self.assertTrue(self.intel.policy(3,10,self.aud(3))["actions"][action])
            episode=self.ident()
            for stage in ("detected","started","applied","verified"):
                self.event(3,episode,stage,problem,action)
        self.assertEqual(self.intel.view()["stats"]["verified"],len(ACTION_KEYS))
    def test_action_revocation_blocks_new_attempt(self):
        self.flags(enabled=True,retry_network=True)
        episode=self.ident()
        self.event(3,episode,"detected","network","retry_network")
        self.flags(enabled=True)
        with self.assertRaises(ValueError):
            self.event(3,episode,"started","network","retry_network")
        self.assertFalse(self.intel.policy(3,10,self.aud(3))["actions"]["retry_network"])
if __name__=="__main__":unittest.main()
