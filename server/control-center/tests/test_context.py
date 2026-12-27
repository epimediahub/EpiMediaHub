import secrets
from test_support import Base, APP, SUPPORT, STORE, I

class ContextReports(Base):
    def send(self,key="A1",issue="wrong_language",context=None,rid=None):
        I.hello(self.device,key,build=2101,version="2.1.1")
        rid=rid or secrets.token_hex(16)
        body={"id":rid,"issue":issue,"confirmed":True,"diagnostic":{"build":2101,"version":"2.1.1","platform":"fire_tv","network":"wifi","playback":True},
              "context":context or {"kind":"episode","scope":"single","title":"Serie A","season":2,"episode":3,"expected":"pl","actual":"it","playlist":"Test"}}
        return rid,I.care(self.device,key,"report_context",body)

    def test_context_separates_and_retry_is_idempotent(self):
        rid,r=self.send()
        self.assertEqual(r.status_code,200)
        first=self.case_of(rid)
        self.assertEqual(self.send(rid=rid)[1].status_code,200)
        self.assertEqual(first,self.case_of(rid))
        second,r=self.send(context={"kind":"episode","scope":"single","title":"Serie A","season":2,"episode":4,"expected":"pl","actual":"it"})
        self.assertEqual(r.status_code,200)
        self.assertNotEqual(first,self.case_of(second))
        self.assertNotEqual(self.row(first)["incident"],self.row(self.case_of(second))["incident"])
        self.assertEqual(self.send(rid=rid,context={"kind":"movie","scope":"single","expected":"de","actual":"it"})[1].status_code,400)

    def test_no_access_to_foreign_case_and_language_switch(self):
        rid,r=self.send()
        self.assertEqual(r.status_code,200)
        cid=self.case_of(rid)
        self.assertEqual(self.b.get("/reseller/support/"+cid).status_code,404)
        text=self.admin.get("/admin/support/"+cid).get_data(as_text=True)
        for word in ("Falsche Sprache","Serie A","Polnisch","Italienisch"):
            self.assertIn(word,text)
        I.post(self.admin,"/admin/sprache",lang="pl",return_to="/admin/support/"+cid)
        text=self.admin.get("/admin/support/"+cid).get_data(as_text=True)
        self.assertIn("Nieprawidłowy język",text)
        self.assertIn("Serie A",text)
        self.assertIn('lang="pl"',text)
        self.assertEqual(I.post(self.admin,"/admin/sprache",lang="invalid",return_to="/admin").status_code,400)
        self.assertEqual(I.post(self.admin,"/admin/sprache",lang="en",return_to="//evil.example").location,"/admin")
        self.assertEqual(self.admin.post("/admin/sprache",data={"lang":"de"}).status_code,403)
        cases=I.care(self.device,"A1",None,{"action":"status"},"/v1/device/epicare/support").get_json()["cases"]
        self.assertEqual(cases[0]["state"],"received")
        self.assertEqual(cases[0]["context"]["expected"],"pl")
        self.assertEqual(I.care(self.device,"B1",None,{"action":"status"},"/v1/device/epicare/support").get_json()["cases"],[])

    def test_media_context_rejects_sensitive_and_wrong_types(self):
        for txt in ("https://provider.example/user/pass","Password: secret","a@b.example"):
            self.assertEqual(self.send(issue="epg_wrong",context={"kind":"live","scope":"single","title":txt})[1].status_code,400)
        self.assertEqual(self.send(issue="epg_wrong",context={"kind":"live","scope":"single","title":"Italia 1","episode":2})[1].status_code,400)

    def test_channels_separate(self):
        a,r=self.send(issue="epg_wrong",context={"kind":"live","scope":"single","title":"Italia 1"})
        self.assertEqual(r.status_code,200)
        b,r=self.send(issue="epg_wrong",context={"kind":"live","scope":"single","title":"Canale 5"})
        self.assertEqual(r.status_code,200)
        self.assertNotEqual(self.case_of(a),self.case_of(b))

    def test_all_languages_render_both_roles(self):
        for role, client, routes in (
            ("admin", self.admin, ("", "/support", "/mitteilungen", "/nachrichten")),
            ("reseller", self.a, ("", "/support", "/mitteilungen", "/nachrichten/dialog")),
        ):
            for language in ("de", "en", "it", "tr", "pl"):
                r=I.post(client,"/"+role+"/sprache",lang=language,return_to="/"+role)
                self.assertEqual(r.status_code,303)
                for route in routes:
                    result=client.get("/"+role+route)
                    self.assertEqual(result.status_code,200)
                    self.assertIn(f'lang="{language}"',result.get_data(as_text=True))
