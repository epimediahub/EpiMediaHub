"""Abnahmetests L1/L2 gegen die zusammengesetzte Instanz. Aufruf: python -m unittest -v test_support
Umgebungsvariable EPI_HANDOFF zeigt auf das entpackte Übergabepaket."""
import json
import os
import re
import sqlite3
import threading
import unittest

import isolated as I

APP = I.boot(os.environ["EPI_HANDOFF"], question_build="2100")
SUPPORT = APP.extensions["control_center"]
STORE = SUPPORT.store
from app import db  # noqa: E402
from control_center.support_store import NotFound, Refused, SCHEMA, TABLES  # noqa: E402

ALL = ("A1", "A2", "B1", "D1", "K1", "T1", "J1", "X1")


class Base(unittest.TestCase):
    def setUp(self):
        with db() as con:
            con.execute("PRAGMA foreign_keys=OFF")
            for t in ("cc_domain_rows","cc_domain_runs","lifetime_licenses", "license_subjects", "annual_device_licenses", "credit_transactions", "credit_orders", "customer_playlists", "pairings", "activations",
                      "update_campaigns", "update_reports", "devices", "audit_log"):
                con.execute(f"DELETE FROM {t}")
            con.execute("DELETE FROM customers WHERE name<>'__EPIMEDIAHUB_UNASSIGNED__'")
            con.execute("DELETE FROM resellers")
        with STORE.tx() as c:
            for t in (*TABLES, "cc_notice_devices","cc_notices","cc_messages", "reports", "incidents", "events", "alerts", "commands", "command_results", "device_state", "pairing_audience", "remote_permissions", "helper_codes"):
                c.execute(f"DELETE FROM {t}")
        self.ids = I.seed(APP)
        self.device = APP.test_client()
        for key in ALL:
            self.assertEqual(I.hello(self.device, key).status_code, 200)
        for flag in ("support", "remote", "trusted_helper"):
            STORE.set_flag(flag, True)
        self.admin, self.a, self.b = I.login(APP, "admin"), I.login(APP, "A"), I.login(APP, "B")

    def report(self, key, issue="live_unavailable", **kw):
        rid, r = I.report(self.device, key, issue, **kw)
        self.assertEqual(r.status_code, 200)
        return self.case_of(rid)

    def case_of(self, rid):
        with STORE.tx() as c:
            return c.execute("SELECT case_id FROM cc_case_reports WHERE report=?", (rid,)).fetchone()[0]

    def row(self, case):
        with STORE.tx() as c:
            return dict(c.execute("SELECT * FROM cc_cases WHERE id=?", (case,)).fetchone())

    def do(self, client, role, case, aktion, **data):
        data.setdefault("version", self.row(case)["version"])
        return I.post(client, f"/{role}/support/{case}", aktion=aktion, **data)

    def allow_remote(self, key):
        self.assertEqual(I.care(self.device, key, "remote_permission", {"enabled": True}).status_code, 200)

    def grant(self, reseller="rA", actions=("diagnose",), build=0):
        SUPPORT.set_permission(self.ids[reseller], actions, build)

    def pair(self, client, path, customer, key="N"):
        """Neues Gerät über den echten Kopplungsweg verbinden."""
        started = self.device.post("/v1/pair/start", json={"device_id": f"NEU-{key}-0001", "device_name": "Neues Gerät", "platform": "firetv"}).get_json()
        I.post(client, path, code=started["code"], customer_id=self.ids[customer])
        done = self.device.post("/v1/pair/status", json={"pairing_secret": started["pairing_secret"]}).get_json()
        self.assertEqual(done["status"], "connected")
        I.TOKENS[key] = done["session_token"]
        I.hello(self.device, key)


class Routing(Base):
    def test_every_origin(self):
        want = {"A1": ("rA", "seller_and_owner"), "B1": ("rB", "seller_and_owner"), "D1": (None, "direct"), "K1": (None, "conflict"),
                "T1": (None, "no_licence"), "J1": (None, "origin_unknown"), "X1": (None, "reseller_disabled")}
        for key, (owner, reason) in want.items():
            row = self.row(self.report(key))
            self.assertEqual((row["reseller"], row["route_reason"], row["level"]), (self.ids.get(owner), reason, 1 if owner else 2), key)

    def test_client_cannot_name_a_reseller(self):
        r = I.care(self.device, "D1", "report", {"id": "a" * 32, "issue": "vpn", "confirmed": True, "diagnostic": {}, "reseller": self.ids["rA"]})
        self.assertEqual(r.status_code, 400)

    def test_duplicate_device_identity_goes_to_admin(self):
        with db() as con:
            con.execute("INSERT INTO devices(customer_id,device_id,platform,session_token_hash,enabled,created_at) VALUES(?,?,?,?,1,'x')",
                        (self.ids["cB1"], "DEMO-A1-7f3a91", "firetv", "anders"))
        self.assertEqual(SUPPORT.route(self.ids["dA1"]).reason, "duplicate")

    def test_foreign_licence_claiming_same_device_never_opens_access(self):
        # license/status ist unauthentifiziert: fremde Lizenz mit gleicher Gerätekennung ergibt Konflikt, keinen Zugriff.
        with db() as con:
            sid = con.execute("INSERT INTO license_subjects(trial_key_hash,current_device_id,trial_started_at,trial_expires_at,created_at,last_seen_at) VALUES('fremd','DEMO-A1-7f3a91','x','x','x','x')").lastrowid
            con.execute("INSERT INTO lifetime_licenses(subject_id,reseller_id,activated_device_id,activated_at) VALUES(?,?,'DEMO-A1-7f3a91','x')", (sid, self.ids["rB"]))
        route = SUPPORT.route(self.ids["dA1"])
        self.assertEqual((route.reseller, route.reason), (None, "conflict"))

    def test_admin_confirmation_only_for_current_owner_and_expires_with_basis(self):
        case = self.report("T1")
        self.assertEqual(self.do(self.admin, "admin", case, "confirm_route").status_code, 303)
        self.assertEqual((self.row(case)["reseller"], self.row(case)["level"]), (self.ids["rA"], 1))
        with db() as con:
            con.execute("UPDATE customers SET reseller_id=? WHERE id=?", (self.ids["rB"], self.ids["cT1"]))
        SUPPORT.sync()
        self.assertIsNone(self.row(case)["reseller"])

    def test_device_paired_by_reseller_goes_to_reseller(self):
        self.pair(self.a, "/reseller/pairings/claim", "cT1")
        case = self.report("N")
        self.assertEqual((self.row(case)["reseller"], self.row(case)["route_reason"]), (self.ids["rA"], "activated"))
        with db() as con:                       # Server räumt abgelaufene Kopplungen auf, der Beleg bleibt
            con.execute("DELETE FROM pairings")
        SUPPORT.sync()
        self.assertEqual(self.row(case)["reseller"], self.ids["rA"])
        self.assertEqual(self.b.get(f"/reseller/support/{case}").status_code, 404)

    def test_device_paired_by_admin_stays_with_admin(self):
        self.pair(self.admin, "/admin/v073/pairings/claim", "cT1")
        self.assertEqual(self.row(self.report("N"))["route_reason"], "no_licence")

    def test_last_activation_counts(self):
        self.pair(self.a, "/reseller/pairings/claim", "cT1")
        self.pair(self.admin, "/admin/v073/pairings/claim", "cT1")
        self.assertIsNone(self.row(self.report("N"))["reseller"])

    def redeem(self, client, path, key):
        html = I.post(client, path).get_data(as_text=True)
        code = re.search(r'class="code">([^<]+)<', html)[1]
        body = self.device.post("/v1/setup/redeem", json={"code": code, "device_id": f"NEU-{key}-0001", "platform": "firetv"}).get_json()
        I.TOKENS[key] = body["session_token"]
        I.hello(self.device, key)
        return self.row(self.report(key))

    def test_setup_code_origin(self):
        customer = self.ids["cT1"]
        self.assertEqual(self.redeem(self.a, f"/reseller/customers/{customer}/activation", "C1")["reseller"], self.ids["rA"])
        self.assertIsNone(self.redeem(self.admin, f"/admin/customers/{customer}/activation", "C2")["reseller"])

    def test_annual_licence_on_device_activated_by_reseller(self):
        self.pair(self.a, "/reseller/pairings/claim", "cJ1")
        with db() as con:
            con.execute("INSERT INTO annual_device_licenses(device_id,granted_at,expires_at) VALUES('NEU-N-0001','2026-01-01T00:00:00Z','2099-01-01T00:00:00Z')")
        self.assertEqual(self.row(self.report("N"))["reseller"], self.ids["rA"])

    def test_activation_never_overrides_reassignment_or_foreign_sale(self):
        self.pair(self.a, "/reseller/pairings/claim", "cT1")
        case = self.report("N")
        with db() as con:
            con.execute("UPDATE customers SET reseller_id=? WHERE id=?", (self.ids["rB"], self.ids["cT1"]))
        SUPPORT.sync()
        self.assertIsNone(self.row(case)["reseller"])
        with db() as con:
            con.execute("UPDATE customers SET reseller_id=? WHERE id=?", (self.ids["rA"], self.ids["cT1"]))
            sid = con.execute("INSERT INTO license_subjects(trial_key_hash,current_device_id,trial_started_at,trial_expires_at,created_at,last_seen_at) VALUES('n','NEU-N-0001','x','x','x','x')").lastrowid
            con.execute("INSERT INTO lifetime_licenses(subject_id,reseller_id,activated_device_id,activated_at) VALUES(?,?,'NEU-N-0001','x')", (sid, self.ids["rB"]))
        device = self.row(case)["device"]
        self.assertEqual(SUPPORT.route(device).reason, "conflict")

    def test_no_credit_or_licence_side_effects(self):
        with db() as con:
            before = [tuple(map(tuple, con.execute(f"SELECT * FROM {t}"))) for t in ("credit_transactions", "lifetime_licenses", "license_subjects")]
        case = self.report("T1")
        self.do(self.admin, "admin", case, "confirm_route")
        self.do(self.a, "reseller", case, "accept")
        self.do(self.a, "reseller", case, "resolve", solution="explained")
        with db() as con:
            after = [tuple(map(tuple, con.execute(f"SELECT * FROM {t}"))) for t in ("credit_transactions", "lifetime_licenses", "license_subjects")]
        self.assertEqual(before, after)


class Isolation(Base):
    def test_other_reseller_cannot_read_list_or_change(self):
        case = self.report("A1")
        self.assertEqual(self.a.get(f"/reseller/support/{case}").status_code, 200)
        self.assertEqual(self.b.get(f"/reseller/support/{case}").status_code, 404)
        for aktion, data in (("accept", {}), ("resolve", {"solution": "explained"}), ("note", {"note": "x"}), ("command", {"command": "diagnose", "confirm": "ja"}),
                             ("escalate", {"reason": "app_bug", "repeatable": "yes", "wish": "fix"}), ("update", {}), ("confirm_route", {})):
            self.assertEqual(self.do(self.b, "reseller", case, aktion, **data).status_code, 404, aktion)
        self.assertEqual(self.row(case)["status"], "new")
        for view in ("todo", "waiting", "escalated", "resolved"):
            self.assertNotIn(case, self.b.get(f"/reseller/support?ansicht={view}&q=Hinterberger").get_data(as_text=True))

    def test_unknown_and_foreign_ids_look_identical(self):
        foreign, missing = self.b.get(f"/reseller/support/{self.report('A1')}"), self.b.get(f"/reseller/support/{'0' * 32}")
        self.assertEqual((foreign.status_code, foreign.data), (missing.status_code, missing.data))

    def test_customer_and_device_pages(self):
        for path in (f"kunden/{self.ids['cA1']}", f"geraete/{self.ids['dA1']}"):
            self.assertEqual(self.a.get("/reseller/" + path).status_code, 200)
            self.assertEqual(self.b.get("/reseller/" + path).status_code, 404)
        self.assertEqual(self.a.get(f"/reseller/geraete/{self.ids['dU']}").status_code, 404)

    def test_lists_counters_search_and_alerts_leak_nothing(self):
        self.report("A1"); self.report("D1")
        for path in ("/reseller", "/reseller/kunden", "/reseller/kunden?q=Hinterberger", "/reseller/geraete?q=DEMO", "/reseller/support", "/reseller/credits"):
            text = self.b.get(path).get_data(as_text=True)
            for secret in ("Hinterberger", "Ingrid", "DEMO-A1", "TV-Service Nord"):
                self.assertNotIn(secret, text.replace('value="Hinterberger"', ""), path)
        self.assertEqual(self.b.get("/reseller/support/hinweise").get_json()["unread"], 0)
        self.assertEqual(SUPPORT.counts(self.ids["rB"]), {"todo": 0, "waiting": 0, "escalated": 0, "reseller": 0})

    def test_incident_numbers_are_own_only(self):
        a, b = self.report("A1"), self.report("B1")
        self.assertEqual(self.row(a)["incident"], self.row(b)["incident"])
        self.assertNotIn("dasselbe Fehlerbild", self.a.get(f"/reseller/support/{a}").get_data(as_text=True))
        self.assertIn("1 weiterer Kunde meldet", self.admin.get(f"/admin/support/{a}").get_data(as_text=True))
        self.assertEqual(self.a.get("/admin/support/vorfaelle").status_code, 302)

    def test_admin_only_routes(self):
        for path in ("/admin", "/admin/support", "/admin/kunden", "/admin/system", "/admin/reseller", f"/admin/geraete/{self.ids['dA1']}", "/admin/klassisch"):
            self.assertIn(self.a.get(path).status_code, (302, 403), path)
        self.assertEqual(self.a.get("/admin/wirkung?scope=global").status_code, 401)
        self.assertEqual(I.post(self.a, f"/admin/reseller/{self.ids['rA']}/rechte", aktion="diagnose").status_code, 302)
        self.assertEqual(SUPPORT.permission(self.ids["rA"])["actions"], ["diagnose"])
        self.assertEqual(I.post(self.a, "/admin/reseller/standardrechte", aktion="refresh_epg").status_code, 302)
        self.assertEqual(SUPPORT.permission(0)["actions"], ["diagnose"])

    def test_every_new_write_route_needs_csrf_and_login(self):
        case = self.report("A1")
        for client, path in ((self.a, f"/reseller/support/{case}"), (self.admin, f"/admin/support/{case}"), (self.admin, f"/admin/reseller/{self.ids['rA']}/rechte"),
                             (self.admin, "/admin/support/vorfaelle/x"), (self.admin, "/admin/support/ruhezeit"), (self.a, "/reseller/support/ruhezeit")):
            self.assertEqual(client.post(path, data={"aktion": "accept", "version": 1}).status_code, 403, path)
        self.assertEqual(self.a.get(f"/reseller/support/{case}").status_code, 200)
        anonymous = APP.test_client()
        self.assertEqual(anonymous.get(f"/reseller/support/{case}").status_code, 302)

    def test_no_credentials_in_support_or_overview_pages(self):
        case = self.report("A1")
        for client, paths in ((self.admin, ("/admin", "/admin/kunden", "/admin/geraete", f"/admin/geraete/{self.ids['dA1']}", f"/admin/support/{case}", "/admin/epicare", "/admin/system")),
                              (self.a, ("/reseller", "/reseller/kunden", f"/reseller/geraete/{self.ids['dA1']}", f"/reseller/support/{case}"))):
            for path in paths:
                text = client.get(path).get_data(as_text=True)
                for secret in ("GEHEIM-PASSWORT", "GEHEIM-NUTZER", I.TOKENS["A1"], "session_token_hash", "scrypt:"):
                    self.assertNotIn(secret, text, path)


class Lifecycle(Base):
    def test_full_handoff_and_return(self):
        case = self.report("A1")
        self.do(self.a, "reseller", case, "accept")
        self.do(self.a, "reseller", case, "escalate", reason="no_solution", repeatable="yes", wish="analyse", note="Neustart ohne Erfolg")
        row = self.row(case)
        self.assertEqual((row["status"], row["level"], row["reseller"]), ("escalated", 2, self.ids["rA"]))
        self.assertIn("Neustart ohne Erfolg", self.admin.get(f"/admin/support/{case}").get_data(as_text=True))
        self.assertIn("Der Admin kümmert sich", self.a.get(f"/reseller/support/{case}").get_data(as_text=True))
        self.do(self.a, "reseller", case, "resolve", solution="explained")         # liegt nicht mehr beim Reseller
        self.assertEqual(self.row(case)["status"], "escalated")
        self.do(self.admin, "admin", case, "return", reason="known_solution")
        self.assertEqual((self.row(case)["level"], self.row(case)["returns"]), (1, 1))
        self.do(self.a, "reseller", case, "escalate", reason="no_solution", repeatable="yes", wish="fix")
        self.do(self.admin, "admin", case, "return", reason="known_solution")      # kein Pingpong
        self.assertEqual(self.row(case)["level"], 2)
        self.do(self.admin, "admin", case, "resolve", solution="platform_fix")
        self.assertEqual(self.row(case)["status"], "resolved")
        self.assertEqual({r["status"] for r in I.care(self.device, "A1", "reports").get_json()["reports"]}, {"resolved"})

    def test_repeated_escalation_creates_one_record(self):
        case = self.report("A1")
        version = self.row(case)["version"]
        for _ in range(3):
            self.do(self.a, "reseller", case, "escalate", version=version, reason="app_bug", repeatable="yes", wish="fix")
        with STORE.tx() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM cc_escalations").fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM cc_alerts WHERE kind='escalated'").fetchone()[0], 1)

    def test_duplicate_reports_share_one_case(self):
        rid, _ = I.report(self.device, "A1")
        I.care(self.device, "A1", "report", {"id": rid, "issue": "live_unavailable", "confirmed": True, "diagnostic": {}})  # abweichende Wiederholung
        first = self.case_of(rid)
        self.assertEqual(self.report("A1"), first)
        self.assertNotEqual(self.report("A1", "vpn", error="none"), first)

    def test_new_report_after_solution_reopens(self):
        case = self.report("A1")
        self.do(self.a, "reseller", case, "resolve", solution="app_restart")
        self.assertEqual(self.report("A1"), case)
        self.assertEqual(self.row(case)["status"], "reopened")

    def test_notes_reject_credentials_and_addresses(self):
        case = self.report("A1")
        for text in ("http://anbieter.example/get.php", "Passwort: geheim", "max@example.org", "10.0.0.12", "x" * 501, "liste.m3u8"):
            with self.assertRaises(Refused):
                SUPPORT.act(case, self.row(case)["version"], "note", self.ids["rA"], note=text)

    def test_admin_private_note_is_invisible_to_reseller(self):
        case = self.report("A1")
        SUPPORT.act(case, self.row(case)["version"], "note", None, note="nur intern", shared=False)
        SUPPORT.act(case, self.row(case)["version"], "note", None, note="für beide", shared=True)
        text = self.a.get(f"/reseller/support/{case}").get_data(as_text=True)
        self.assertIn("für beide", text)
        self.assertNotIn("nur intern", text)

    def test_question_and_answer(self):
        case = self.report("A1")
        self.do(self.a, "reseller", case, "accept")
        self.do(self.a, "reseller", case, "ask", question="other_apps")
        path = "/v1/device/epicare/support"
        status = I.care(self.device, "A1", None, {"action": "status"}, path).get_json()["cases"][0]
        self.assertEqual((status["text"], status["question"]["text"]), ("Bitte kurz antworten", "Funktionieren andere Apps mit Internet?"))
        answer = {"action": "answer", "question": status["question"]["id"], "answer": "no"}
        self.assertEqual(I.care(self.device, "B1", None, answer, path).status_code, 400)       # fremdes Gerät
        self.assertEqual(I.care(self.device, "A1", None, answer, path).status_code, 200)
        self.assertEqual(I.care(self.device, "A1", None, answer, path).status_code, 200)       # idempotent
        self.assertEqual(I.care(self.device, "A1", None, dict(answer, answer="yes"), path).status_code, 400)
        self.assertEqual(self.row(case)["status"], "working")
        self.assertEqual(self.device.post(path, json={"action": "status"}, headers={"Authorization": "Bearer falsch-falsch-falsch"}).status_code, 401)

    def test_old_app_cannot_be_asked(self):
        I.hello(self.device, "A1", build=2010, version="2.0.5")
        case = self.report("A1")
        with self.assertRaises(Refused):
            SUPPORT.act(case, self.row(case)["version"], "ask", self.ids["rA"], question="still")

    def test_global_incident_resolves_both_levels(self):
        a, b = self.report("A1"), self.report("B1")
        I.post(self.admin, f"/admin/support/vorfaelle/{self.row(a)['incident']}", aktion="known", note="Ursache gefunden, Update folgt")
        self.assertIn("Ursache gefunden", self.b.get(f"/reseller/support/{b}").get_data(as_text=True))
        I.post(self.admin, f"/admin/support/vorfaelle/{self.row(a)['incident']}", aktion="resolve", confirm="ja")
        self.assertEqual({self.row(a)["status"], self.row(b)["status"]}, {"resolved"})

    def test_legacy_epicare_resolution_is_followed(self):
        case = self.report("D1")
        STORE.resolve(self.row(case)["incident"], "resolved")
        SUPPORT.sync()
        self.assertEqual(self.row(case)["status"], "resolved")

    def test_helper_code_report_is_routed(self):
        code = I.care(self.device, "A1", "helper_code", {"confirmed": True}).get_json()["code"]
        c = APP.test_client(); c.get("/epicare/help")
        with c.session_transaction() as s: token = s["_epicare_help_csrf"]
        self.assertEqual(c.post("/epicare/help", data={"_epicare_help_csrf": token, "code": code, "issue": "no_audio", "confirm": "yes"}).status_code, 200)
        self.assertEqual([r["issue"] for r in SUPPORT.queue(self.ids["rA"])], ["no_audio"])


class Changes(Base):
    def test_reseller_change_moves_case_and_cancels_work(self):
        self.allow_remote("A1"); self.grant()
        case = self.report("A1")
        cid = SUPPORT.command(case, "diagnose", self.ids["rA"])
        SUPPORT.act(case, self.row(case)["version"], "note", self.ids["rA"], note="Notiz von A")
        I.post(self.admin, f"/admin/v080/customers/{self.ids['cA1']}/reseller", reseller_id=self.ids["rB"])
        self.assertEqual(self.a.get(f"/reseller/support/{case}").status_code, 404)
        self.assertEqual(self.b.get(f"/reseller/support/{case}").status_code, 404)              # Konflikt: erst Admin
        self.assertEqual((self.row(case)["reseller"], self.row(case)["route_reason"]), (None, "conflict"))
        with STORE.tx() as c:
            self.assertEqual(c.execute("SELECT status FROM commands WHERE id=?", (cid,)).fetchone()[0], "cancelled")
        self.do(self.admin, "admin", case, "confirm_route")
        text = self.b.get(f"/reseller/support/{case}").get_data(as_text=True)
        self.assertIn("Meldung eingegangen", text)
        self.assertNotIn("Notiz von A", text)
        self.assertIn("Notiz von A", self.admin.get(f"/admin/support/{case}").get_data(as_text=True))

    def test_access_ends_before_next_sync(self):
        """Direkter Zugriff nach Entzug, ohne dass zuvor eine Liste geladen wurde."""
        case = self.report("A1")
        with db() as con:
            con.execute("UPDATE customers SET reseller_id=NULL WHERE id=?", (self.ids["cA1"],))
        with self.assertRaises(NotFound):
            SUPPORT.act(case, self.row(case)["version"], "accept", self.ids["rA"])

    def test_disabled_reseller_loses_session_and_cases(self):
        case = self.report("A1")
        I.post(self.admin, f"/admin/v080/resellers/{self.ids['rA']}/toggle")
        self.assertEqual(self.a.get(f"/reseller/support/{case}").status_code, 302)
        SUPPORT.sync()
        self.assertEqual((self.row(case)["level"], self.row(case)["route_reason"]), (2, "reseller_disabled"))

    def test_resolved_case_disappears_after_reassignment(self):
        case = self.report("A1")
        self.do(self.a, "reseller", case, "resolve", solution="explained")
        self.assertEqual(len(SUPPORT.queue(self.ids["rA"], "resolved")), 1)
        with db() as con:
            con.execute("UPDATE customers SET reseller_id=? WHERE id=?", (self.ids["rB"], self.ids["cA1"]))
        self.assertEqual(SUPPORT.queue(self.ids["rA"], "resolved"), [])

    def test_device_moved_to_other_customer(self):
        case = self.report("A1")
        I.post(self.admin, f"/admin/v070/devices/{self.ids['dA1']}/move", customer_id=self.ids["cB1"])
        SUPPORT.sync()
        row = self.row(case)
        self.assertEqual((row["status"], row["solution"], row["reseller"], row["diag"]), ("resolved", "device_moved", None, "{}"))
        self.assertNotIn(case, self.b.get(f"/reseller/geraete/{self.ids['dA1']}").get_data(as_text=True))

    def test_deleted_device_closes_case(self):
        case = self.report("A1")
        I.post(self.a, f"/reseller/devices/{self.ids['dA1']}/delete", confirm=f"DELETE_DEVICE:{self.ids['dA1']}")
        SUPPORT.sync()
        self.assertEqual(self.row(case)["solution"], "device_removed")

    def test_several_devices_of_one_customer_stay_separate(self):
        with db() as con:
            con.execute("UPDATE devices SET customer_id=? WHERE id=?", (self.ids["cA1"], self.ids["dD1"]))   # direkt verkauftes Gerät
        I.hello(self.device, "D1")
        a, d = self.report("A1"), self.report("D1")
        self.assertEqual((self.row(a)["reseller"], self.row(d)["reseller"], self.row(d)["route_reason"]), (self.ids["rA"], None, "conflict"))

    def test_admin_work_is_not_taken_away(self):
        case = self.report("T1")
        self.do(self.admin, "admin", case, "accept")
        with STORE.tx() as c:
            c.execute("INSERT INTO cc_origins VALUES('DEMO-T1-7f3a91',?,?,'pairing','2026-01-01')", (self.ids["cT1"], self.ids["rA"]))
        SUPPORT.sync()
        self.assertEqual(self.row(case)["level"], 2)


class Maintenance(Base):
    def setUp(self):
        super().setUp()
        self.case = self.report("A1")

    def commands(self):
        r = I.care(self.device, "A1", "poll")
        from epicare_service.signatures import unb64
        return json.loads(unb64(r.get_json()["commands"]["body"]))["payload"]

    def test_all_conditions_are_required(self):
        A = self.ids["rA"]
        for prepare in (lambda: self.grant(actions=()), lambda: self.grant(), lambda: STORE.set_flag("remote", False)):
            prepare()
            with self.assertRaises(Refused):
                SUPPORT.command(self.case, "diagnose", A)
        STORE.set_flag("remote", True)
        self.allow_remote("A1")
        self.assertTrue(SUPPORT.command(self.case, "diagnose", A))
        with self.assertRaises(Refused):
            SUPPORT.command(self.case, "diagnose", A)        # Doppelauftrag
        with self.assertRaises(Refused):
            SUPPORT.command(self.case, "refresh_epg", A)     # nicht freigegeben
        for name in ("restore_good", "set_player_profile"):  # nie delegierbar
            with self.assertRaises(Refused):
                self.grant(actions=(name,))
            self.do(self.a, "reseller", self.case, "command", command=name, confirm="ja", profile="auto")
        self.assertEqual([c["action"] for c in self.commands()], ["diagnose"])

    def test_owner_change_between_enqueue_and_delivery(self):
        self.allow_remote("A1"); self.grant()
        cid = SUPPORT.command(self.case, "diagnose", self.ids["rA"])
        with db() as con:
            con.execute("UPDATE customers SET reseller_id=? WHERE id=?", (self.ids["rB"], self.ids["cA1"]))
        self.assertEqual(I.care(self.device, "A1", "claim", {"id": cid}).status_code, 400)
        self.assertEqual(self.commands(), [])

    def test_permission_revoked_between_poll_and_claim(self):
        self.allow_remote("A1"); self.grant()
        cid = SUPPORT.command(self.case, "diagnose", self.ids["rA"])
        self.assertEqual(len(self.commands()), 1)
        self.grant(actions=())
        self.assertEqual(I.care(self.device, "A1", "claim", {"id": cid}).status_code, 400)

    def test_customer_consent_withdrawn(self):
        self.allow_remote("A1"); self.grant()
        cid = SUPPORT.command(self.case, "diagnose", self.ids["rA"])
        I.care(self.device, "A1", "remote_permission", {"enabled": False})
        self.assertEqual(I.care(self.device, "A1", "claim", {"id": cid}).status_code, 400)

    def test_escalation_and_takeover_cancel_reseller_commands(self):
        self.allow_remote("A1"); self.grant()
        for aktion, client, role, data in (("escalate", self.a, "reseller", dict(reason="app_bug", repeatable="yes", wish="fix")), ("take", self.admin, "admin", {})):
            with self.subTest(aktion):
                cid = SUPPORT.command(self.case, "diagnose", self.ids["rA"])
                self.do(client, role, self.case, aktion, **data)
                self.assertEqual(I.care(self.device, "A1", "claim", {"id": cid}).status_code, 400)
                if aktion == "escalate":
                    self.do(self.admin, "admin", self.case, "return", reason="need_info")

    def test_diagnosis_roundtrip_and_revoked_pairing(self):
        self.allow_remote("A1"); self.grant()
        cid = SUPPORT.command(self.case, "diagnose", self.ids["rA"])
        self.assertEqual(I.care(self.device, "A1", "claim", {"id": cid}).status_code, 200)
        self.assertEqual(I.care(self.device, "A1", "claim", {"id": cid}).status_code, 400)      # Replay
        self.assertEqual(I.care(self.device, "A1", "complete", {"id": cid, "result": "success", "diagnostic": {"network": "wifi", "free_mb": 900}}).status_code, 200)
        self.assertIn("Ausgeführt", self.a.get(f"/reseller/support/{self.case}").get_data(as_text=True))
        with db() as con:
            con.execute("UPDATE devices SET enabled=0 WHERE id=?", (self.ids["dA1"],))
        self.assertEqual(I.care(self.device, "A1", "poll").status_code, 401)

    def test_default_is_diagnosis_and_escalation_only(self):
        self.allow_remote("A1")
        self.assertTrue(SUPPORT.command(self.case, "diagnose", self.ids["rA"]))
        with self.assertRaises(Refused):
            SUPPORT.command(self.case, "refresh_epg", self.ids["rA"])
        self.do(self.a, "reseller", self.case, "escalate", reason="no_rights", repeatable="yes", wish="action")
        self.assertEqual(self.row(self.case)["level"], 2)

    def test_central_default_reaches_every_reseller_including_new_ones(self):
        I.post(self.admin, "/admin/reseller/standardrechte", aktion=["diagnose", "refresh_epg"])
        self.assertEqual(SUPPORT.permission(self.ids["rA"])["actions"], ["diagnose", "refresh_epg"])
        I.post(self.admin, "/admin/v080/resellers", name="Neu", username="neu", password="passwort-neu")
        with db() as con:
            new = con.execute("SELECT id FROM resellers WHERE username='neu'").fetchone()[0]
        self.assertEqual(SUPPORT.permission(new)["actions"], ["diagnose", "refresh_epg"])

    def test_individual_rights_survive_default_until_replaced(self):
        A = self.ids["rA"]
        rights = f"/admin/reseller/{A}/rechte"
        I.post(self.admin, rights, modus="eigene", aktion="refresh_vod")
        I.post(self.admin, "/admin/reseller/standardrechte", aktion="diagnose")
        self.assertEqual(SUPPORT.permission(A)["actions"], ["refresh_vod"])
        I.post(self.admin, rights, modus="standard", aktion="refresh_vod")
        self.assertTrue(SUPPORT.permission(A)["inherited"])
        I.post(self.admin, rights, modus="eigene", aktion="refresh_vod")
        I.post(self.admin, "/admin/reseller/standardrechte", aktion="refresh_epg", alle="ja")
        self.assertEqual(SUPPORT.permission(A)["actions"], ["refresh_epg"])
        I.post(self.admin, "/admin/reseller/standardrechte", aktion="restore_good")          # nie delegierbar
        self.assertEqual(SUPPORT.permission(0)["actions"], ["refresh_epg"])

    def test_removing_default_cancels_open_orders(self):
        self.allow_remote("A1")
        cid = SUPPORT.command(self.case, "diagnose", self.ids["rA"])
        I.post(self.admin, "/admin/reseller/standardrechte")
        self.assertEqual(I.care(self.device, "A1", "claim", {"id": cid}).status_code, 400)

    def test_delegated_update_is_optional_and_yields_to_admin(self):
        self.assertIn("nicht freigegeben", self.message(self.a, "update"))
        self.grant(build=2110)
        self.do(self.a, "reseller", self.case, "update")
        with db() as con:
            row = tuple(con.execute("SELECT scope,scope_id,mode,target_build FROM update_campaigns").fetchone())
        self.assertEqual(row, ("device", self.ids["dA1"], "optional", 2110))
        self.assertIn("bereits eine Update-Vorgabe", self.message(self.a, "update"))
        I.post(self.admin, f"/admin/reseller/{self.ids['rA']}/rechte", modus="eigene", aktion="diagnose", update_build=0)
        with db() as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM update_campaigns").fetchone()[0], 0)

    def message(self, client, aktion):
        self.do(client, "reseller", self.case, aktion)
        return client.get(f"/reseller/support/{self.case}").get_data(as_text=True)


class Concurrency(Base):
    def race(self, *jobs):
        gate, out = threading.Barrier(len(jobs)), []

        def run(job):
            gate.wait()
            try:
                out.append(("ok", job()))
            except (Refused, NotFound) as exc:
                out.append(("no", type(exc).__name__))
        threads = [threading.Thread(target=run, args=(j,)) for j in jobs]
        [t.start() for t in threads]; [t.join(30) for t in threads]
        return out

    def test_two_tabs_only_one_wins(self):
        case = self.report("A1")
        v = self.row(case)["version"]
        out = self.race(*[lambda s=s: SUPPORT.act(case, v, "resolve", self.ids["rA"], solution=s) for s in ("explained", "network", "app_restart", "update")])
        self.assertEqual(sum(o[0] == "ok" for o in out), 1)

    def test_parallel_sync_adopts_each_report_once(self):
        rid = "b" * 32
        STORE.submit_report(self.ids["dA1"], self.ids["cA1"], {"id": rid, "issue": "vpn", "confirmed": True, "diagnostic": {}})
        self.race(*[SUPPORT.sync] * 6)
        with STORE.tx() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM cc_cases").fetchone()[0], 1)

    def test_escalate_against_admin_takeover(self):
        case = self.report("A1")
        v = self.row(case)["version"]
        out = self.race(lambda: SUPPORT.act(case, v, "escalate", self.ids["rA"], reason="app_bug", repeatable="no", wish="fix"), lambda: SUPPORT.act(case, v, "take", None))
        self.assertEqual(sorted(o[0] for o in out), ["no", "ok"])
        self.assertEqual(self.row(case)["level"], 2)


class SessionsAndShell(Base):
    def test_password_change_ends_reseller_session(self):
        self.assertEqual(self.a.get("/reseller").status_code, 200)
        I.post(self.admin, f"/admin/v080/resellers/{self.ids['rA']}/update", name="TV-Service Nord", username="reseller-a", password="ganz-neues-passwort", customer_limit=0, device_limit=0)
        self.assertEqual(self.a.get("/reseller").status_code, 302)

    def test_cookie_without_binding_is_rejected(self):
        for key, path in (("admin", "/admin"), ("reseller_id", "/reseller")):
            c = APP.test_client()
            with c.session_transaction() as s:
                s[key] = True if key == "admin" else self.ids["rA"]
            self.assertEqual(c.get(path).status_code, 302)

    def test_one_session_has_one_role(self):
        c = I.login(APP, "A")
        c.get("/admin/login")
        I.post(c, "/admin/login", password="test-admin-passwort")
        self.assertEqual(c.get("/admin").status_code, 200)
        self.assertEqual(c.get("/reseller").status_code, 302)

    def test_old_redirects_lead_to_detail_pages(self):
        r = I.post(self.admin, f"/admin/v070/devices/{self.ids['dA1']}/sync")
        self.assertEqual(r.headers["Location"], f"/admin/geraete/{self.ids['dA1']}")
        r = I.post(self.a, f"/reseller/customers/{self.ids['cA1']}/rename", name="Neuer Name")
        self.assertEqual(r.headers["Location"], f"/reseller/kunden/{self.ids['cA1']}")
        r = I.post(self.a, f"/reseller/customers/{self.ids['cA1']}/delete", confirm=f"DELETE:{self.ids['cA1']}")
        self.assertEqual(r.headers["Location"], "/reseller/kunden")

    def test_support_outage_does_not_block_administration_or_device(self):
        original, SUPPORT.sync = SUPPORT.sync, lambda *a: (_ for _ in ()).throw(sqlite3.OperationalError("simuliert"))
        try:
            self.assertEqual(self.admin.get("/admin/kunden").status_code, 200)
            self.assertEqual(I.report(self.device, "A1")[1].status_code, 200)
        finally:
            SUPPORT.sync = original
        self.assertEqual(len(SUPPORT.queue(self.ids["rA"])), 1)     # Meldung wird nachgeholt

    def test_every_legacy_form_target_is_still_reachable(self):
        """Alle POST-Ziele der bisherigen Hauptansichten müssen im neuen Dashboard vorkommen."""
        def targets(client, paths):
            found = set()
            for p in paths:
                html = client.get(p).get_data(as_text=True)
                for tag in re.findall(r"<form\b[^>]*>", html):
                    if "post" in tag.lower():
                        action = re.search(r'action="([^"]*)"', tag)
                        found.add(re.sub(r"\d+", "N", action[1] if action else p))
            return found
        old = targets(self.admin, ["/admin/klassisch"])
        new = targets(self.admin, ["/admin", "/admin/kunden", "/admin/geraete", "/admin/reseller", "/admin/system"] + [f"/admin/kunden/{self.ids[k]}" for k in ("cA1", "cD1")]
                      + [f"/admin/geraete/{self.ids[k]}" for k in ("dA1", "dD1", "dT1", "dJ1", "dU")] + [f"/admin/reseller/{self.ids['rA']}"])
        self.assertEqual(old - new, set())

    def test_additive_schema_can_be_rolled_back(self):
        with STORE.tx() as c:
            tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertTrue(set(TABLES) <= tables)
        self.assertFalse(re.search(r"\b(ALTER|DROP)\b", SCHEMA))


if __name__ == "__main__":
    unittest.main()
