"""Calls every route of a running server over HTTP.

Start the server first (`docker compose up` or `uvicorn script.backend.main:app`), then run:
    python -m tests.functional.routes
Another address: FUNCTIONAL_URL=http://host:port python -m tests.functional.routes

The tests run in order and share the data they create. Verification codes are read straight from the
cache the server uses (Redis on localhost, or data/cache when the server runs without Redis).
Needs RATE_LIMIT high enough for ~200 requests; on a 429 the test waits for the next window.
"""

import os
import sys
import time
import unittest
import uuid
from pathlib import Path

import httpx
import redis
from diskcache import Cache

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from script.backend.repository.cache.manage import CACHE_DIR

URL = os.getenv("FUNCTIONAL_URL", "http://localhost:8000")
PASSWORD = "Senha1234"
CSV = b"produto,valor,data\nA,10,2026-01-01\nB,20,2026-01-02\nA,30,2026-02-01\nB,40,2026-02-02\n"
MODEL_DOWN = {502, 503, 504}


def read_code(kind: str, email: str) -> str | None:
    key = f"{kind}:{email}"
    try:
        client = redis.Redis(host="localhost", port=int(os.getenv("REDIS_PORT") or 6379), socket_timeout=2, decode_responses=True)
        value = client.get(key)
    except redis.RedisError:
        value = None
    if value is None and CACHE_DIR.exists():
        with Cache(str(CACHE_DIR)) as cache:
            value = cache.get(key)
    return value


def call(client: httpx.Client, method: str, path: str, **kwargs) -> httpx.Response:
    response = client.request(method, path, **kwargs)
    if response.status_code == 429:  # rate limit window is 60 s
        time.sleep(61)
        response = client.request(method, path, **kwargs)
    return response


class Api:
    """A client with its own cookies, plus short helpers."""

    def __init__(self) -> None:
        self.http = httpx.Client(base_url=URL, timeout=120)
        self.user: dict = {}
        self.email = ""
        self.username = ""

    def __call__(self, method: str, path: str, **kwargs) -> httpx.Response:
        return call(self.http, method, path, **kwargs)


def new_api(tag: str) -> Api:
    api = Api()
    suffix = uuid.uuid4().hex[:8]
    api.username = f"func_{tag}_{suffix}"
    api.email = f"datapilot.func.{tag}.{suffix}@gmail.com"
    return api


class RoutesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        httpx.get(f"{URL}/openapi.json", timeout=5).raise_for_status()  # server down: the error is raised
        cls.a = new_api("a")
        cls.b = new_api("b")
        cls.anon = Api()
        cls.ids: dict[str, int] = {}

    @classmethod
    def tearDownClass(cls) -> None:
        for api in (cls.a, cls.b, cls.anon):
            api.http.close()

    def expect(self, response: httpx.Response, *statuses: int) -> dict | list | None:
        self.assertIn(response.status_code, statuses, f"{response.request.method} {response.request.url.path}: {response.text[:300]}")
        return response.json() if response.content else None

    def model(self, response: httpx.Response) -> dict | None:
        """Agent routes need the language model; a model that is down skips the test."""
        if response.status_code in MODEL_DOWN:
            self.skipTest(f"Model unavailable: {response.text[:150]}")
        return self.expect(response, 200)

    def sign_up(self, api: Api) -> None:
        sent = self.expect(api("POST", "/sender/create-account", json={"email": api.email}), 202)
        self.assertEqual((sent["sent"], sent["type"], sent["email"]), (True, "create_account", api.email))
        self.assertNotIn("code", sent)
        code = read_code("create_account", api.email)
        self.assertIsNotNone(code, "The code was not found in the cache")
        body = {
            "name": "Func Test", "username": api.username, "email": api.email, "password": PASSWORD,
            "age": 30, "gender": "PREFIRO NÃO DIZER", "code": code,
        }
        created = self.expect(api("POST", "/users/", json=body), 201)
        self.assertTrue(created["authenticated"])
        api.user = created["user"]

    # ----- 01 sender and users -----

    def test_01_sender_validation(self) -> None:
        self.expect(self.anon("POST", "/sender/create-account", json={"email": "not-an-email"}), 422)
        self.expect(self.anon("POST", "/sender/create-account", json={"email": "a@gmail.com", "extra": 1}), 422)
        self.expect(self.anon("POST", "/sender/change-password", json={"email": f"nobody.{uuid.uuid4().hex}@gmail.com"}), 404)
        self.expect(self.anon("POST", "/sender/auth2"), 401)

    def test_02_create_accounts(self) -> None:
        self.expect(self.anon("POST", "/users/", json={"name": "x"}), 422)
        self.sign_up(self.a)
        self.sign_up(self.b)
        self.assertIn("X-token_user", self.a.http.cookies)
        self.assertIn("X-refresh_user", self.a.http.cookies)

    def test_03_create_account_rules(self) -> None:
        self.expect(self.anon("POST", "/sender/create-account", json={"email": self.a.email}), 409)
        body = {
            "name": "Func", "username": self.a.username, "email": f"datapilot.func.other.{uuid.uuid4().hex[:8]}@gmail.com",
            "password": PASSWORD, "age": 30, "gender": "MASCULINO", "code": "000000",
        }
        self.expect(self.anon("POST", "/users/", json=body), 409)
        self.expect(self.anon("POST", "/users/", json={**body, "username": f"func_{uuid.uuid4().hex[:8]}"}), 400)
        self.expect(self.anon("POST", "/users/", json={**body, "email": "someone@outlook.com"}), 422)
        self.expect(self.anon("POST", "/users/", json={**body, "password": "weakpass"}), 422)

    def test_04_me(self) -> None:
        me = self.expect(self.a("GET", "/users/"), 200)
        self.assertEqual((me["email"], me["username"]), (self.a.email, self.a.username.lower()))
        self.assertNotIn("password", me)
        updated = self.expect(self.a("PATCH", "/users/", json={"name": "Func Renamed", "age": 31}), 200)
        self.assertEqual((updated["name"], updated["age"]), ("Func Renamed", 31))
        self.expect(self.a("PATCH", "/users/", json={}), 400)
        self.expect(self.a("PATCH", "/users/", json={"username": self.b.username}), 409)
        self.expect(self.a("PATCH", "/users/", json={"password": "weak"}), 422)

    # ----- 02 auth -----

    def test_05_auth_login_refresh_logout(self) -> None:
        a = self.a
        self.expect(self.anon("POST", "/auth/", json={"identifier": a.email, "password": "Wrong1234"}), 401)
        self.expect(self.anon("POST", "/auth/", json={"identifier": "nobody@gmail.com", "password": PASSWORD}), 401)
        self.expect(self.anon("POST", "/auth/", json={"identifier": a.email}), 422)

        self.expect(a("POST", "/auth/logout"), 200)
        self.expect(a("GET", "/users/"), 401)

        by_username = self.expect(a("POST", "/auth/", json={"identifier": a.username, "password": PASSWORD}), 200)
        self.assertTrue(by_username["authenticated"])
        self.expect(a("POST", "/auth/logout"), 200)
        by_email = self.expect(a("POST", "/auth/", json={"identifier": a.email, "password": PASSWORD}), 200)
        self.assertEqual(by_email["user"]["email"], a.email)

        refreshed = self.expect(a("POST", "/auth/refresh"), 200)
        self.assertTrue(refreshed["authenticated"])
        self.expect(a("GET", "/users/"), 200)
        self.expect(self.anon("POST", "/auth/refresh"), 401)

    def test_06_change_password_email(self) -> None:
        sent = self.expect(self.anon("POST", "/sender/change-password", json={"email": self.a.email}), 202)
        self.assertEqual(sent["type"], "change_password")
        code = read_code("change_password", self.a.email)
        self.assertIsNotNone(code)

        other = "Outra1234"
        body = {"email": self.a.email, "code": code, "password": other}
        self.expect(self.anon("POST", "/users/reset-password", json={**body, "code": "000000" if code != "000000" else "111111"}), 400)
        self.expect(self.anon("POST", "/users/reset-password", json={**body, "password": "weak"}), 422)
        self.expect(self.anon("POST", "/users/reset-password", json={**body, "email": f"nobody.{uuid.uuid4().hex}@gmail.com"}), 400)
        self.assertEqual(self.expect(self.anon("POST", "/users/reset-password", json=body), 200), {"reset": True})
        self.expect(self.anon("POST", "/users/reset-password", json=body), 400)  # one use only

        self.expect(self.anon("POST", "/auth/", json={"identifier": self.a.email, "password": PASSWORD}), 401)
        self.expect(self.a("POST", "/auth/", json={"identifier": self.a.email, "password": other}), 200)
        self.expect(self.a("PATCH", "/users/", json={"password": PASSWORD}), 200)  # back to the password the other tests use

    def test_07_two_factor_login(self) -> None:
        a = self.a
        self.expect(a("PATCH", "/users/", json={"auth2": True}), 200)
        self.expect(a("POST", "/auth/logout"), 200)

        pending = self.expect(a("POST", "/auth/", json={"identifier": a.email, "password": PASSWORD}), 202)
        self.assertEqual((pending["authenticated"], pending["auth2_required"]), (False, True))
        self.expect(a("GET", "/users/"), 401)

        sent = self.expect(a("POST", "/sender/auth2"), 202)
        self.assertEqual(sent["type"], "auth2")
        code = read_code("auth2", a.email)
        self.assertIsNotNone(code)
        self.expect(a("POST", "/sender/auth2"), 401)  # the two-factor cookie is used up

        wrong = "000000" if code != "000000" else "111111"
        self.expect(a("POST", "/auth/", json={"identifier": a.email, "password": PASSWORD, "code": wrong}), 401)
        logged = self.expect(a("POST", "/auth/", json={"identifier": a.email, "password": PASSWORD, "code": code}), 200)
        self.assertTrue(logged["authenticated"])
        self.expect(a("POST", "/auth/", json={"identifier": a.email, "password": PASSWORD, "code": code}), 401)  # one use only

        self.expect(a("PATCH", "/users/", json={"auth2": False}), 200)

    # ----- 03 conversations and messages -----

    def test_10_conversations(self) -> None:
        a, b = self.a, self.b
        self.expect(a("POST", "/conversations/", json={"title": ""}), 422)
        created = self.expect(a("POST", "/conversations/", json={"title": "Primeira"}), 201)
        cid = self.ids["conversation"] = created["id"]
        self.assertEqual(self.expect(a("GET", f"/conversations/{cid}"), 200)["title"], "Primeira")
        listed = self.expect(a("GET", "/conversations/", params={"limit": 10}), 200)
        self.assertIn(cid, [item["id"] for item in listed["items"]])
        renamed = self.expect(a("PATCH", "/conversations/", params={"conversation_id": cid}, json={"title": "Renomeada"}), 200)
        self.assertEqual(renamed["title"], "Renomeada")
        self.expect(a("GET", "/conversations/", params={"limit": 0}), 422)
        self.expect(a("GET", "/conversations/999999999"), 404)
        self.expect(b("GET", f"/conversations/{cid}"), 404)  # another user's
        self.expect(b("PATCH", "/conversations/", params={"conversation_id": cid}, json={"title": "x"}), 404)
        self.expect(b("DELETE", "/conversations/", params={"conversation_id": cid}), 404)

    def test_11_messages(self) -> None:
        a, b = self.a, self.b
        cid = self.ids["conversation"]
        self.expect(a("POST", "/messages/", json={"conversation_id": cid, "role": "robot", "content": "x"}), 422)
        self.expect(a("POST", "/messages/", json={"conversation_id": 999999999, "role": "user", "content": "x"}), 404)
        created = self.expect(a("POST", "/messages/", json={"conversation_id": cid, "role": "user", "content": "Olá"}), 201)
        mid = self.ids["message"] = created["id"]
        self.assertEqual(self.expect(a("GET", f"/messages/{mid}"), 200)["content"], "Olá")
        listed = self.expect(a("GET", "/messages/", params={"conversation_id": cid}), 200)
        self.assertIn(mid, [item["id"] for item in listed["items"]])
        edited = self.expect(a("PATCH", "/messages/", params={"message_id": mid}, json={"content": "Editada"}), 200)
        self.assertEqual(edited["content"], "Editada")
        self.expect(a("PATCH", "/messages/", params={"message_id": mid}, json={"content": None}), 422)
        self.expect(b("GET", f"/messages/{mid}"), 404)
        self.expect(b("DELETE", "/messages/", params={"message_id": mid}), 404)

    # ----- 04 dashboards -----

    def test_20_dashboards(self) -> None:
        a, b = self.a, self.b
        self.expect(a("POST", "/dashboards/", json={"title": "x", "data_source_id": 999999999}), 400)
        created = self.expect(a("POST", "/dashboards/", json={"title": "Painel", "prompt": "vendas"}), 201)
        did = self.ids["dashboard"] = created["id"]
        self.assertEqual(self.expect(a("GET", f"/dashboards/{did}"), 200)["title"], "Painel")
        listed = self.expect(a("GET", "/dashboards/"), 200)
        self.assertIn(did, [item["id"] for item in listed["items"]])
        changed = self.expect(a("PATCH", "/dashboards/", params={"dashboard_id": did}, json={"title": "Painel 2", "is_outdated": True}), 200)
        self.assertEqual((changed["title"], changed["is_outdated"]), ("Painel 2", True))
        self.expect(a("PATCH", "/dashboards/", params={"dashboard_id": did}, json={"title": None}), 422)
        self.expect(b("GET", f"/dashboards/{did}"), 404)
        self.expect(b("PATCH", "/dashboards/", params={"dashboard_id": did}, json={"title": "x"}), 404)

    def test_21_dashboard_charts(self) -> None:
        a, b = self.a, self.b
        did = self.ids["dashboard"]
        body = {"dashboard_id": did, "chart_type": "bar", "title": "Vendas", "chart_data": {"x": [1, 2], "y": [3, 4]}}
        self.expect(b("POST", "/dashboard-charts/", json=body), 404)
        created = self.expect(a("POST", "/dashboard-charts/", json=body), 201)
        chart = self.ids["chart"] = created["id"]
        self.assertEqual(self.expect(a("GET", f"/dashboard-charts/{chart}"), 200)["title"], "Vendas")
        listed = self.expect(a("GET", "/dashboard-charts/", params={"dashboard_id": did}), 200)
        self.assertIn(chart, [item["id"] for item in listed["items"]])
        changed = self.expect(a("PATCH", "/dashboard-charts/", params={"chart_id": chart}, json={"title": "Vendas 2", "chart_type": "line"}), 200)
        self.assertEqual((changed["title"], changed["chart_type"]), ("Vendas 2", "line"))
        self.expect(a("PATCH", "/dashboard-charts/", params={"chart_id": chart}, json={"chart_data": None}), 422)
        self.expect(b("GET", f"/dashboard-charts/{chart}"), 404)
        self.expect(b("DELETE", "/dashboard-charts/", params={"chart_id": chart}), 404)

    def test_22_dashboard_chart_settings(self) -> None:
        a, b = self.a, self.b
        did, chart = self.ids["dashboard"], self.ids["chart"]
        self.expect(b("POST", "/dashboard-chart-settings/", json={"dashboard_id": did}), 404)
        self.expect(a("POST", "/dashboard-chart-settings/", json={"dashboard_id": did, "chart_id": 999999999}), 400)
        created = self.expect(a("POST", "/dashboard-chart-settings/", json={"dashboard_id": did, "chart_id": chart, "chart_color": "#ff0000"}), 201)
        sid = self.ids["setting"] = created["id"]
        again = self.expect(a("POST", "/dashboard-chart-settings/", json={"dashboard_id": did, "chart_id": chart, "chart_color": "#00ff00"}), 201)
        self.assertEqual((again["id"], again["chart_color"]), (sid, "#00ff00"))  # saving again replaces
        self.assertEqual(self.expect(a("GET", f"/dashboard-chart-settings/{sid}"), 200)["chart_id"], chart)
        listed = self.expect(a("GET", "/dashboard-chart-settings/", params={"dashboard_id": did}), 200)
        self.assertIn(sid, [item["id"] for item in listed["items"]])
        changed = self.expect(a("PATCH", "/dashboard-chart-settings/", params={"setting_id": sid}, json={"show_legend": False}), 200)
        self.assertFalse(changed["show_legend"])
        self.expect(a("PATCH", "/dashboard-chart-settings/", params={"setting_id": sid}, json={"show_legend": None}), 422)
        self.expect(b("GET", f"/dashboard-chart-settings/{sid}"), 404)
        self.expect(b("DELETE", "/dashboard-chart-settings/", params={"setting_id": sid}), 404)

    # ----- 05 collaborations and notifications -----

    def test_30_collaborations(self) -> None:
        a, b = self.a, self.b
        did, b_id = self.ids["dashboard"], self.b.user["user_id"]
        self.expect(a("POST", "/dashboard-collaborations/", json={"dashboard_id": did, "collaborator_user_id": a.user["user_id"], "permission": "read"}), 400)
        self.expect(a("POST", "/dashboard-collaborations/", json={"dashboard_id": did, "collaborator_user_id": 999999999, "permission": "read"}), 404)
        self.expect(b("POST", "/dashboard-collaborations/", json={"dashboard_id": did, "collaborator_user_id": a.user["user_id"], "permission": "read"}), 404)
        self.expect(a("POST", "/dashboard-collaborations/", json={"dashboard_id": did, "collaborator_user_id": b_id, "permission": "owner"}), 422)

        invited = self.expect(a("POST", "/dashboard-collaborations/", json={"dashboard_id": did, "collaborator_user_id": b_id, "permission": "read"}), 201)
        cid = self.ids["collaboration"] = invited["id"]
        self.assertEqual(invited["status"], "pending")
        # the invitation leaves a notification for the invited user and one for the owner
        received = self.expect(b("GET", "/collaboration-notifications/"), 200)["items"]
        self.assertIn(("invitation", cid), [(item["notification_type"], item["collaboration_id"]) for item in received])
        sent = self.expect(a("GET", "/collaboration-notifications/"), 200)["items"]
        self.assertIn("invitation_sent", [item["notification_type"] for item in sent])
        self.assertIn("dashboard_created", [item["notification_type"] for item in sent])
        for api in (a, b):
            self.assertEqual(self.expect(api("GET", f"/dashboard-collaborations/{cid}"), 200)["id"], cid)
            listed = self.expect(api("GET", "/dashboard-collaborations/", params={"dashboard_id": did}), 200)
            self.assertIn(cid, [item["id"] for item in listed["items"]])

        self.expect(a("PATCH", "/dashboard-collaborations/", params={"collaboration_id": cid}, json={"permission": "edit"}), 200)
        self.expect(b("PATCH", "/dashboard-collaborations/", params={"collaboration_id": cid}, json={"permission": "full"}), 404)  # only the owner
        self.expect(a("POST", "/dashboard-collaborations/respond", params={"collaboration_id": cid}, json={"response": "accepted"}), 404)  # only the invited
        self.expect(b("POST", "/dashboard-collaborations/respond", params={"collaboration_id": cid}, json={"response": "maybe"}), 422)
        answered = self.expect(b("POST", "/dashboard-collaborations/respond", params={"collaboration_id": cid}, json={"response": "accepted"}), 200)
        self.assertEqual(answered["status"], "accepted")
        self.expect(b("POST", "/dashboard-collaborations/respond", params={"collaboration_id": cid}, json={"response": "declined"}), 404)  # no longer pending

        self.expect(b("DELETE", "/dashboard-collaborations/", params={"collaboration_id": 999999999}), 404)

        # who is who, and what the accepted collaborator can reach
        people = self.expect(a("GET", "/dashboard-collaborations/", params={"dashboard_id": did}), 200)["items"][0]
        self.assertEqual(people["collaborator"]["user_id"], b_id)
        self.assertTrue(people["dashboard_title"])
        found = self.expect(a("GET", "/users/lookup", params={"username": b.user["username"]}), 200)
        self.assertEqual(found["user_id"], b_id)
        self.expect(a("GET", "/users/lookup", params={"username": a.user["username"]}), 404)  # not yourself
        self.expect(a("GET", "/users/lookup", params={"username": "nao_existe_mesmo"}), 404)

        shared = self.expect(b("GET", "/dashboards/shared"), 200)["items"]
        self.assertIn(did, [item["id"] for item in shared])
        self.assertEqual(self.expect(b("GET", f"/dashboards/{did}"), 200)["access"], "edit")
        self.assertEqual(self.expect(a("GET", f"/dashboards/{did}"), 200)["access"], "owner")
        self.expect(b("POST", "/dashboard-chart-settings/", json={"dashboard_id": did, "chart_color": "#112233"}), 201)
        self.expect(a("PATCH", "/dashboard-collaborations/", params={"collaboration_id": cid}, json={"permission": "read"}), 200)
        self.expect(b("POST", "/dashboard-chart-settings/", json={"dashboard_id": did, "chart_color": "#112233"}), 403)
        self.expect(a("PATCH", "/dashboard-collaborations/", params={"collaboration_id": cid}, json={"permission": "edit"}), 200)

    def test_31_notifications(self) -> None:
        a, b = self.a, self.b
        self.expect(a("POST", "/collaboration-notifications/", json={"message": "", "notification_type": "invite"}), 422)
        created = self.expect(a("POST", "/collaboration-notifications/", json={
            "message": "Convite", "notification_type": "invite", "dashboard_id": self.ids["dashboard"],
        }), 202)
        nid = self.ids["notification"] = created["id"]
        self.assertFalse(created["is_read"])
        self.assertEqual(self.expect(a("GET", f"/collaboration-notifications/{nid}"), 200)["message"], "Convite")
        listed = self.expect(a("GET", "/collaboration-notifications/"), 200)
        self.assertIn(nid, [item["id"] for item in listed["items"]])
        self.expect(b("GET", f"/collaboration-notifications/{nid}"), 404)

        marked = self.expect(a("PATCH", "/collaboration-notifications/read-all"), 200)
        self.assertGreaterEqual(marked["updated"], 1)
        self.assertTrue(self.expect(a("GET", f"/collaboration-notifications/{nid}"), 200)["is_read"])
        read = self.expect(a("PATCH", "/collaboration-notifications/", params={"notification_id": nid}, json={"is_read": True}), 200)
        self.assertTrue(read["is_read"])
        self.expect(a("PATCH", "/collaboration-notifications/", params={"notification_id": nid}, json={"is_read": False}), 400)  # only "read" is supported
        self.expect(b("DELETE", "/collaboration-notifications/", params={"notification_id": nid}), 404)

    # ----- 06 data sources -----

    def test_32_share_links(self) -> None:
        a, b = self.a, self.b
        created = self.expect(a("POST", "/dashboards/", json={"title": "Com link"}), 201)
        did = created["id"]
        self.expect(a("POST", "/dashboard-share-links/", json={"dashboard_id": did, "permission": "owner"}), 422)
        self.expect(a("POST", "/dashboard-share-links/", json={"dashboard_id": did, "expires_in_days": 2}), 422)
        self.expect(b("POST", "/dashboard-share-links/", json={"dashboard_id": did}), 404)  # not the owner

        link = self.expect(a("POST", "/dashboard-share-links/", json={"dashboard_id": did, "permission": "read", "expires_in_days": 7}), 201)
        token = link["token"]
        self.assertEqual((link["permission"], link["uses"]), ("read", 0))
        self.assertIn(link["id"], [item["id"] for item in self.expect(a("GET", "/dashboard-share-links/", params={"dashboard_id": did}), 200)["items"]])
        self.expect(b("GET", "/dashboard-share-links/", params={"dashboard_id": did}), 404)

        self.expect(self.anon("GET", "/dashboard-share-links/preview", params={"token": token}), 401)
        self.expect(b("GET", "/dashboard-share-links/preview", params={"token": "x" * 40}), 404)
        preview = self.expect(b("GET", "/dashboard-share-links/preview", params={"token": token}), 200)
        self.assertEqual((preview["dashboard_id"], preview["permission"], preview["is_owner"]), (did, "read", False))
        self.expect(a("POST", "/dashboard-share-links/join", json={"token": token}), 400)  # the owner

        self.expect(b("GET", f"/dashboards/{did}"), 404)
        joined = self.expect(b("POST", "/dashboard-share-links/join", json={"token": token}), 200)
        self.assertEqual((joined["status"], joined["permission"]), ("accepted", "read"))
        self.expect(b("GET", f"/dashboards/{did}"), 200)
        again = self.expect(b("POST", "/dashboard-share-links/join", json={"token": token}), 200)
        self.assertTrue(again["already_had_access"])
        self.assertEqual(self.expect(a("GET", "/dashboard-share-links/", params={"dashboard_id": did}), 200)["items"][0]["uses"], 1)

        self.expect(b("DELETE", "/dashboard-share-links/", params={"link_id": link["id"]}), 404)  # not the owner
        self.assertTrue(self.expect(a("DELETE", "/dashboard-share-links/", params={"link_id": link["id"]}), 200)["deleted"])
        self.expect(b("GET", "/dashboard-share-links/preview", params={"token": token}), 404)  # revoked
        self.expect(b("GET", f"/dashboards/{did}"), 200)  # the people who already joined keep the access

        self.expect(a("DELETE", "/dashboards/", params={"dashboard_id": did}), 202)

    def test_33_delete_account_email(self) -> None:
        a = self.a
        self.expect(self.anon("POST", "/sender/delete-account"), 401)
        sent = self.expect(a("POST", "/sender/delete-account"), 202)
        self.assertEqual((sent["sent"], sent["type"], sent["email"]), (True, "delete_account", a.email))
        self.assertNotIn("code", sent)
        self.assertIsNotNone(read_code("delete_account", a.email), "The code was not found in the cache")
        # this account has a password, so the code is not needed (and not used) to delete it
        self.expect(a("GET", "/users/"), 200)

    def test_34_admin_routes_are_closed_to_users(self) -> None:
        a = self.a
        for method, path in (("GET", "/admin/stats"), ("GET", "/admin/users"), ("GET", "/admin/dashboards")):
            with self.subTest(route=f"{method} {path}"):
                self.assertEqual(self.anon(method, path).status_code, 401)
                self.assertEqual(a(method, path).status_code, 403)
        self.expect(a("POST", "/admin/notifications", json={"message": "oi"}), 403, 422)
        self.assertIn("available", self.expect(self.anon("GET", "/admin/bootstrap"), 200))

    def test_40_data_sources(self) -> None:
        a, b = self.a, self.b
        empty = self.expect(a("GET", "/data-sources/"), 200)
        self.assertEqual((empty["data_sources"], empty["count"]), ([], 0))

        self.expect(a("POST", "/data-sources/file", files={"file": ("v.csv", CSV)}), 422)  # no name
        self.expect(a("POST", "/data-sources/file", data={"name": "x"}), 422)  # no file
        self.expect(a("POST", "/data-sources/file", data={"name": "x"}, files={"file": ("v.txt", b"a")}), 400)
        self.expect(a("POST", "/data-sources/file", data={"name": "x"}, files={"file": ("v.csv", b"")}), 400)
        self.expect(a("POST", "/data-sources/file", data={"name": "x"}, files={"file": ("v.json", b"not json")}), 400)

        # SQL sources: what is refused before any connection is made, and a database that cannot be reached
        url = "postgresql+asyncpg://u:p@127.0.0.1:1/db"
        sql = {"name": "x", "database_url": url, "query": "SELECT 1"}
        self.expect(a("POST", "/data-sources/sql", json={**sql, "database_url": "mysql://u:p@h/db"}), 400)
        self.expect(a("POST", "/data-sources/sql", json={**sql, "query": "DROP TABLE users"}), 400)
        self.expect(a("POST", "/data-sources/sql", json={**sql, "query": "SELECT 1; SELECT 2"}), 400)
        self.expect(a("POST", "/data-sources/sql", json={**sql, "extra": 1}), 422)
        self.expect(a("POST", "/data-sources/sql", json=sql), 400)  # nothing listens on that port
        self.expect(a("PATCH", "/data-sources/sql?data_source_id=999999", json={"query": "SELECT 1"}), 404)

        created = self.expect(a("POST", "/data-sources/file", data={"name": "Vendas"}, files={"file": ("vendas.csv", CSV)}), 201)["data_source"]
        sid = self.ids["source"] = created["id"]
        self.assertEqual((created["name"], created["file_name"], created["source_type"]), ("Vendas", "vendas.csv", "file"))
        self.assertEqual((created["row_count"], created["column_count"]), (4, 3))
        self.assertEqual(created["file_data"][0], {"produto": "A", "valor": 10, "data": "2026-01-01"})

        listed = self.expect(a("GET", "/data-sources/"), 200)
        self.assertEqual(listed["count"], 1)
        self.assertEqual(self.expect(a("GET", f"/data-sources/{sid}"), 200)["data_source"]["id"], sid)
        self.expect(b("GET", f"/data-sources/{sid}"), 404)
        self.expect(b("PATCH", "/data-sources/file", params={"data_source_id": sid}, files={"file": ("v.csv", CSV)}), 404)
        self.expect(b("DELETE", "/data-sources/", params={"data_source_id": sid}), 404)

        renamed = self.expect(a("PATCH", "/data-sources/", params={"data_source_id": sid}, json={"name": "Vendas 2"}), 200)
        self.assertEqual(renamed["data_source"]["name"], "Vendas 2")
        self.expect(a("PATCH", "/data-sources/", params={"data_source_id": sid}, json={}), 422)
        self.expect(a("PATCH", "/data-sources/file", params={"data_source_id": sid}, files={"file": ("v.exe", b"a")}), 400)
        replaced = self.expect(a("PATCH", "/data-sources/file", params={"data_source_id": sid}, data={"name": "Vendas 3"}, files={"file": ("novo.csv", b"x,y\n1,2\n")}), 200)["data_source"]
        self.assertEqual((replaced["name"], replaced["file_name"], replaced["row_count"]), ("Vendas 3", "novo.csv", 1))
        self.expect(a("PATCH", "/data-sources/file", params={"data_source_id": sid}, files={"file": ("vendas.csv", CSV)}), 200)  # back to the original

        dashboard = self.expect(a("POST", "/dashboards/", json={"title": "Com fonte", "data_source_id": sid}), 201)
        linked = self.expect(a("GET", "/data-sources/linked-dashboards", params={"data_source_id": sid}), 200)
        self.assertEqual((linked["count"], linked["dashboards"][0]["id"]), (1, dashboard["id"]))
        self.expect(a("DELETE", "/dashboards/", params={"dashboard_id": dashboard["id"]}), 202)

        self.expect(a("GET", "/data-sources/999999999"), 404)
        self.expect(a("GET", "/data-sources/linked-dashboards", params={"data_source_id": 999999999}), 404)
        self.expect(a("GET", "/data-sources/linked-dashboards"), 422)
        self.expect(a("PATCH", "/data-sources/", params={"data_source_id": 999999999}, json={"name": "x"}), 404)
        self.expect(a("PATCH", "/data-sources/file", params={"data_source_id": 999999999}, files={"file": ("v.csv", CSV)}), 404)
        self.expect(a("DELETE", "/data-sources/", params={"data_source_id": 999999999}), 404)

    # ----- 07 agents -----

    def test_50_agents_validation_and_missing_data(self) -> None:
        a = self.a
        self.expect(a("POST", "/agents/chat", json={"question": ""}), 422)
        self.expect(a("POST", "/agents/chat-intent", json={}), 422)
        self.expect(a("POST", "/agents/analysis", json={"analysis_id": "not-a-uuid"}), 422)
        self.expect(a("POST", "/agents/analysis", json={"analysis_id": str(uuid.uuid4()), "question": "?"}), 404)
        self.expect(a("POST", "/agents/multi-analysis", json={"charts": []}), 422)
        self.expect(a("POST", "/agents/data", json={"data_source_id": 999999999, "question": "?"}), 404)
        self.expect(a("POST", "/agents/dashboard", data={"prompt": "x"}), 400)
        self.expect(a("POST", "/agents/dashboard", data={"data_source_id": "999999999"}), 404)
        self.expect(a("POST", "/agents/dashboard", data={"data_source_id": "1"}, files={"file": ("a.csv", b"a,b\n1,2\n")}), 400)
        self.expect(a("POST", "/agents/dashboard", files={"file": ("a.txt", b"a,b\n1,2\n")}), 400)
        self.expect(a("POST", "/agents/dashboard", files={"file": ("a.csv", b"")}), 400)
        self.expect(self.b("POST", "/agents/data", json={"data_source_id": self.ids["source"], "question": "?"}), 404)  # another user's
        self.expect(a("POST", "/agents/dashboard-planner", json={"schema": {}}), 422)
        self.expect(a("POST", "/agents/dashboard-general", json={"plan": {}, "schema": {"a": "int"}, "metrics": []}), 422)
        self.expect(a("POST", "/agents/dashboard-specific", json={"plan": {}, "schema": {"a": "int"}, "metrics": [{"a": 1}]}), 422)

    def test_51_agents_with_the_model(self) -> None:
        a = self.a
        history = [{"role": "user", "content": "Oi"}, {"role": "assistant", "content": "Olá"}]
        schema = {"columns": {"produto": "string", "valor": "int"}}
        plan = {"charts": [{"type": "bar", "x": "produto", "y": "valor"}]}
        metrics = [{"produto": "A", "valor": 10}, {"produto": "B", "valor": 20}]
        charts = [{"type": "bar", "title": "Vendas", "data": metrics}]

        calls = [
            ("/agents/chat", {"question": "O que é um dashboard?", "history": history}),
            ("/agents/chat-intent", {"question": "Quero um gráfico de vendas", "history": history}),
            ("/agents/multi-analysis", {"question": "Resuma", "charts": charts}),
            ("/agents/dashboard-planner", {"user_prompt": "vendas por produto", "schema": schema}),
            ("/agents/dashboard-general", {"plan": plan, "schema": schema, "metrics": metrics}),
            ("/agents/dashboard-specific", {"user_prompt": "só o produto A", "plan": plan, "schema": schema, "metrics": metrics}),
            ("/agents/dashboard-multi-general", {"plan": plan, "schema": schema, "charts": charts}),
            ("/agents/dashboard-multi-specific", {"user_prompt": "só o produto A", "plan": plan, "schema": schema, "charts": charts}),
        ]
        source = self.ids["source"]
        with self.subTest(route="/agents/data"):
            answer = self.model(a("POST", "/agents/data", json={"data_source_id": source, "question": "Qual o total de valor por produto?", "history": history}))
            self.assertTrue(answer["output"].strip())

        for label, request in (
            ("data_source_id", {"data": {"data_source_id": str(source), "prompt": "valor por produto"}}),
            ("file", {"data": {"prompt": "valor por produto"}, "files": {"file": ("vendas.csv", CSV)}}),
        ):
            with self.subTest(route=f"/agents/dashboard ({label})"):
                dashboard = self.model(a("POST", "/agents/dashboard", **request))
                self.assertIn(dashboard["engine"], ("polars", "spark"))
                self.assertIsInstance(dashboard["charts"], list)
                self.assertGreater(dashboard["analysis_expires_in"], 0)
                analysis = self.model(a("POST", "/agents/analysis", json={"analysis_id": dashboard["analysis_id"], "question": "Resuma"}))
                self.assertEqual(analysis["analysis_id"], dashboard["analysis_id"])
                self.assertTrue(analysis["output"].strip())
                self.expect(self.b("POST", "/agents/analysis", json={"analysis_id": dashboard["analysis_id"], "question": "Resuma"}), 404)  # another user's

        for path, body in calls:
            with self.subTest(route=path):
                answer = self.model(a("POST", path, json=body))
                self.assertIsInstance(answer["output"], str)
                self.assertTrue(answer["output"].strip())

    # ----- 08 every protected route needs a login -----

    def test_60_protected_routes_need_login(self) -> None:
        routes = [
            ("GET", "/users/"), ("PATCH", "/users/"), ("DELETE", "/users/"),
            ("GET", "/conversations/"), ("POST", "/conversations/"), ("GET", "/conversations/1"),
            ("PATCH", "/conversations/?conversation_id=1"), ("DELETE", "/conversations/?conversation_id=1"),
            ("GET", "/messages/"), ("POST", "/messages/"), ("GET", "/messages/1"),
            ("PATCH", "/messages/?message_id=1"), ("DELETE", "/messages/?message_id=1"),
            ("GET", "/dashboards/"), ("POST", "/dashboards/"), ("GET", "/dashboards/1"),
            ("PATCH", "/dashboards/?dashboard_id=1"), ("DELETE", "/dashboards/?dashboard_id=1"),
            ("GET", "/dashboard-charts/"), ("POST", "/dashboard-charts/"), ("GET", "/dashboard-charts/1"),
            ("PATCH", "/dashboard-charts/?chart_id=1"), ("DELETE", "/dashboard-charts/?chart_id=1"),
            ("GET", "/dashboard-chart-settings/"), ("POST", "/dashboard-chart-settings/"), ("GET", "/dashboard-chart-settings/1"),
            ("PATCH", "/dashboard-chart-settings/?setting_id=1"), ("DELETE", "/dashboard-chart-settings/?setting_id=1"),
            ("GET", "/dashboard-collaborations/"), ("POST", "/dashboard-collaborations/"), ("GET", "/dashboard-collaborations/1"),
            ("PATCH", "/dashboard-collaborations/?collaboration_id=1"), ("POST", "/dashboard-collaborations/respond?collaboration_id=1"),
            ("DELETE", "/dashboard-collaborations/?collaboration_id=1"),
            ("GET", "/collaboration-notifications/"), ("POST", "/collaboration-notifications/"), ("PATCH", "/collaboration-notifications/read-all"),
            ("GET", "/collaboration-notifications/1"), ("PATCH", "/collaboration-notifications/?notification_id=1"),
            ("DELETE", "/collaboration-notifications/?notification_id=1"),
            ("GET", "/data-sources/"), ("GET", "/data-sources/linked-dashboards?data_source_id=1"), ("GET", "/data-sources/1"),
            ("PATCH", "/data-sources/?data_source_id=1"), ("POST", "/data-sources/file"), ("PATCH", "/data-sources/file?data_source_id=1"), ("DELETE", "/data-sources/?data_source_id=1"),
            ("GET", "/dashboard-share-links/?dashboard_id=1"), ("POST", "/dashboard-share-links/"), ("DELETE", "/dashboard-share-links/?link_id=1"),
            ("GET", "/dashboard-share-links/preview?token=" + "x" * 40), ("POST", "/dashboard-share-links/join"),
            ("POST", "/sender/delete-account"), ("GET", "/admin/stats"),
            ("POST", "/agents/chat"), ("POST", "/agents/chat-intent"), ("POST", "/agents/analysis"), ("POST", "/agents/multi-analysis"),
            ("POST", "/agents/data"), ("POST", "/agents/dashboard"), ("POST", "/agents/dashboard-planner"),
            ("POST", "/agents/dashboard-general"), ("POST", "/agents/dashboard-specific"),
            ("POST", "/agents/dashboard-multi-general"), ("POST", "/agents/dashboard-multi-specific"),
        ]
        for method, path in routes:
            with self.subTest(route=f"{method} {path}"):
                self.assertEqual(self.anon(method, path).status_code, 401)

    # ----- 09 clean up -----

    def test_90_deletes(self) -> None:
        a = self.a
        ids = self.ids
        deleted = self.expect(a("DELETE", "/messages/", params={"message_id": ids["message"]}), 200)
        self.assertEqual((deleted["deleted"], deleted["id"]), (True, ids["message"]))
        self.expect(a("GET", f"/messages/{ids['message']}"), 404)

        self.expect(a("DELETE", "/collaboration-notifications/", params={"notification_id": ids["notification"]}), 200)
        self.expect(a("DELETE", "/dashboard-chart-settings/", params={"setting_id": ids["setting"]}), 200)
        self.expect(a("DELETE", "/dashboard-charts/", params={"chart_id": ids["chart"]}), 200)
        self.expect(a("DELETE", "/dashboard-collaborations/", params={"collaboration_id": ids["collaboration"]}), 200)
        self.expect(a("GET", f"/dashboard-collaborations/{ids['collaboration']}"), 404)

        deleted_source = self.expect(a("DELETE", "/data-sources/", params={"data_source_id": ids["source"]}), 202)
        self.assertEqual((deleted_source["deleted"], deleted_source["id"]), (True, ids["source"]))
        self.expect(a("GET", f"/data-sources/{ids['source']}"), 404)
        self.expect(a("DELETE", "/dashboards/", params={"dashboard_id": ids["dashboard"]}), 202)
        self.expect(a("GET", f"/dashboards/{ids['dashboard']}"), 404)
        self.expect(a("DELETE", "/conversations/", params={"conversation_id": ids["conversation"]}), 202)
        self.expect(a("GET", f"/conversations/{ids['conversation']}"), 404)

    def test_91_delete_accounts(self) -> None:
        for api in (self.a, self.b):
            deleted = self.expect(api("DELETE", "/users/"), 202)
            self.assertEqual((deleted["deleted"], deleted["id"]), (True, api.user["user_id"]))
            self.expect(self.anon("POST", "/auth/", json={"identifier": api.email, "password": PASSWORD}), 401)


if __name__ == "__main__":
    unittest.main(verbosity=2, failfast=True)
