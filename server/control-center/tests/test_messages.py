import json
from test_support import Base,APP,STORE,db,I
from epicare_service.signatures import unb64
from control_center.support_store import Refused,NotFound

class Messages(Base):
    def setUp(self):
        super().setUp();self.msg=APP.extensions["control_center_messages"]
    def snap(self,k,build=2101):
        r=I.hello(self.device,k,build,"2.1.1")
        self.assertEqual(r.status_code,200)
        return json.loads(unb64(r.get_json()["envelope"]["body"]))["payload"]
    def test_threads(self):
        p="/admin/nachrichten/"+str(self.ids["rA"])
        self.assertEqual(I.post(self.admin,p,body="Testnachricht an Nord").status_code,303)
        self.assertEqual(self.msg.unread(self.ids["rA"]),1)
        self.assertEqual(self.msg.unread(self.ids["rB"]),0)
        self.assertNotIn(b"Testnachricht an Nord",self.b.get("/reseller/nachrichten/dialog").data)
        self.assertIn(b"Testnachricht an Nord",self.a.get("/reseller/nachrichten/dialog").data)
        self.assertEqual(self.msg.unread(self.ids["rA"]),0)
        self.assertEqual(I.post(self.a,"/reseller/nachrichten/dialog",body="Antwort vom Reseller").status_code,303)
        self.assertEqual(self.msg.unread(),1)
        self.assertIn(b"Antwort vom Reseller",self.admin.get(p).data)
        self.assertEqual(self.msg.unread(),0)
        self.assertNotEqual(self.a.get(p).status_code,200)
    def test_reseller_scoped_delivery(self):
        a=self.ids["rA"]
        with self.assertRaises(Refused):self.msg.notice(a,"all",0,"Wartung","Morgen Wartung","interrupt",24,"yes")
        with self.assertRaises(Refused):self.msg.notice(a,"customer",self.ids["cB1"],"Wartung","Morgen Wartung","normal",24,"yes")
        count=self.msg.notice(a,"all",0,"Wartung","Morgen Wartung","normal",24,"yes")
        self.assertEqual(count,2)
        self.assertNotIn("notices",self.snap("A1",2100))
        result=self.snap("A1")["notices"];self.assertEqual(len(result),1)
        self.assertEqual(self.snap("B1")["notices"],[])
        self.assertEqual(self.snap("D1")["notices"],[])
        nid=result[0]["id"]
        self.assertEqual(I.care(self.device,"B1","notice_ack",{"id":nid}).status_code,400)
        self.assertEqual(I.care(self.device,"A1","notice_ack",{"id":nid}).status_code,200)
        self.assertEqual(self.snap("A1")["notices"],[])
        self.assertEqual(self.msg.history(a)[0]["acknowledged"],1)
        self.msg.revoke(a,nid)
        self.assertEqual(self.snap("A2")["notices"],[])
    def test_admin_and_poll(self):
        self.snap("D1")
        with self.assertRaises(Refused):self.msg.notice(None,"all",0,"Hinweis","Test","interrupt",1,"no")
        self.assertEqual(self.msg.notice(None,"customer",self.ids["cD1"],"Hinweis","Test","interrupt",1,"yes"),1)
        r=I.care(self.device,"D1","poll",{})
        self.assertEqual(r.status_code,200)
        payload=json.loads(unb64(r.get_json()["envelope"]["body"]))["payload"]
        self.assertIn("commands",r.get_json())
        self.assertEqual(payload["notices"][0]["mode"],"interrupt")
        self.assertEqual(self.snap("A1")["notices"],[])
        self.assertEqual(self.device.post("/v1/device/epicare",json={"action":"notice_ack","payload":{"id":"a"*32}}).status_code,401)
    def test_ui_security(self):
        for client,role in ((self.a,"reseller"),(self.admin,"admin")):
            path="/"+role+"/mitteilungen"
            page=client.get(path);self.assertEqual(page.status_code,200)
            self.assertNotIn(b"session_token_hash",page.data)
            self.assertEqual(client.post(path,data={"title":"Test"}).status_code,403)
            self.assertEqual(client.get(path+"/vorschau?target=all:0").status_code,200)
        self.assertNotIn(b"Sofort (Wiedergabe",self.a.get("/reseller/mitteilungen").data)
        self.assertIn(b"Sofort (Wiedergabe",self.admin.get("/admin/mitteilungen").data)
