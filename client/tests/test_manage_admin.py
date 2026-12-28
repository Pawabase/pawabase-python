"""The management plane (``pb.manage``) and user administration (``pb.admin``): paths, bodies and query strings as the server defines them."""

import httpx
import pytest

from tests.conftest import make, make_async

FLOWS = "/flows/v1/manage"
AUTH = "/auth/v1/manage"
MAIL = "/mail/v1/manage"
OPS = "/ops/v1/manage"
REALTIME = "/realtime/v1/manage"
PLATFORM = "/platform/v1"
STUDIO = "/studio/v1/manage"


@pytest.fixture
def sk(wire):
    wire.answer(httpx.Response(200, json={"data": []}))
    return make(wire, key="pb_sk_x", environment="production")


def test_every_service_is_bound_to_the_client(wire, sk):
    from pawabase.manage import SERVICES

    for name in SERVICES:
        assert getattr(sk.manage, name).prefix
    assert sk.manage.environment("staging").flows.prefix == sk.manage.flows.prefix


def test_definitions_use_names(wire, sk):
    sk.manage.flows.list()
    assert wire.last.url.path == f"{FLOWS}/flows" and wire.query() == {}
    sk.manage.flows.replace("a b", {"name": "a b"})
    assert wire.last.method == "PUT" and wire.last.url.raw_path == f"{FLOWS}/flows/a%20b".encode()
    sk.manage.policies.remove("p")
    assert wire.last.method == "DELETE" and wire.last.url.path == f"{PLATFORM}/policies/p"


def test_keys_and_secrets(wire, sk):
    sk.manage.keys.create("ci", role="secret", scopes=["routes:invoke"], allowed_ips=["10.0.0.0/8"])
    assert wire.last.url.path == f"{PLATFORM}/keys" and wire.json() == {
        "name": "ci", "role": "secret", "scopes": ["routes:invoke"], "allowed_ips": ["10.0.0.0/8"], "allowed_routes": [],
    }
    sk.manage.keys.rotate("k1", grace_hours=2)
    assert wire.last.url.path == f"{PLATFORM}/keys/k1/rotate" and wire.json() == {"grace_hours": 2}
    sk.manage.secrets.set("STRIPE_KEY", "v", rotate_every_days=30)
    assert wire.last.method == "PUT" and wire.json() == {"value": "v", "description": "", "rotate_every_days": 30}
    sk.manage.secrets.rollback("STRIPE_KEY")
    assert wire.last.url.path == f"{MAIL}/secrets/STRIPE_KEY/rollback"


def test_jobs_cache_and_schedules_send_what_the_server_reads(wire, sk):
    sk.manage.jobs.replay(job="send_mail", since_minutes=30, dry_run=True)
    assert wire.last.url.path == f"{FLOWS}/jobs/replay" and wire.json() == {"status": "failed", "job": "send_mail", "since_minutes": 30, "limit": 200, "dry_run": True, "ids": []}
    sk.manage.cache.invalidate(tags=["resource:posts"])
    assert wire.json() == {"tags": ["resource:posts"], "resources": []}


def test_observability_alarms_and_audit(wire, sk):
    sk.manage.observability.logs(q="timeout", minutes=15)
    assert wire.last.url.path == f"{OPS}/logs" and wire.query() == {"q": "timeout", "minutes": "15", "limit": "200"}
    sk.manage.observability.metric_series("errors", compare_previous=True)
    assert wire.query()["compare"] == "previous"
    sk.manage.alarms.create(name="5xx", metric="errors", threshold=10, recipients=["ops@x.io"])
    assert wire.json()["comparison"] == "gt" and wire.json()["recipients"] == ["ops@x.io"]
    sk.manage.alarms.history()
    assert wire.last.url.path == f"{OPS}/alarm-events"
    sk.manage.health.audit(actor="ada")
    assert wire.last.url.path == f"{OPS}/audit" and wire.query() == {"actor": "ada"}


def test_code_calls_use_the_studio_manage_prefix(wire, sk):
    sk.manage.environments.code()
    assert wire.last.url.path == f"{STUDIO}/code"
    sk.manage.environments.plan_code({"app.pwa": "x"}, variables={"SITE": "https://x"})
    assert wire.last.url.path == f"{STUDIO}/code/plan" and wire.json() == {"files": {"app.pwa": "x"}, "variables": {"SITE": "https://x"}}
    sk.manage.environments.deploy_code({"app.pwa": "x"}, revision="r1")
    assert wire.last.url.path == f"{STUDIO}/code/deploy"
    sk.manage.environments.check_app({"app.pwa": "x"})
    assert wire.last.url.path == f"{STUDIO}/code/check"
    sk.manage.environments.install_app({"app.pwa": "x"})
    assert wire.last.url.path == f"{STUDIO}/code/install"
    sk.manage.environments.reload_code()
    assert wire.last.url.path == f"{STUDIO}/code/reload"


def test_user_administration_is_environment_scoped(wire, sk):
    sk.admin.users.update("u1", disabled=True)
    assert wire.last.method == "PATCH" and wire.last.url.path == f"{AUTH}/users/u1" and wire.json() == {"disabled": True}
    sk.admin.users.create(email="a@b.io", password="pw", roles=["editor"])
    assert wire.json()["roles"] == ["editor"] and wire.json()["email_verified"] is True
    sk.admin.users.revoke("u1", ["posts:write"])
    assert wire.last.method == "DELETE" and wire.json() == {"permissions": ["posts:write"]}
    sk.admin.roles.put("editor", ["posts:*"])
    assert wire.last.method == "PUT" and wire.last.url.path == f"{AUTH}/roles"
    sk.admin.orgs.add_member("acme", email="a@b.io", role="admin")
    assert wire.last.url.path == f"{AUTH}/orgs/acme/members"
    sk.admin.users.search(status="locked")
    assert wire.last.url.path == f"{AUTH}/users" and wire.query()["status"] == "locked"
    sk.admin.users.activity("u1", weeks=10)
    assert wire.last.method == "GET" and wire.last.url.path == f"{AUTH}/users/u1/activity" and wire.query() == {"weeks": "10"}
    sk.admin.users.timeline("u1", type="account", before="2026-10-30T10:00:00+00:00")
    assert wire.last.url.path == f"{AUTH}/users/u1/timeline" and wire.query() == {"type": "account", "limit": "50", "before": "2026-10-30T10:00:00+00:00"}
    sk.admin.insight.events(failed=True)
    assert wire.query() == {"failed": "true", "limit": "100"}


async def test_the_same_methods_are_awaitable_on_the_async_client(wire):
    wire.answer(httpx.Response(200, json={"data": []}))
    client = make_async(wire, key="pb_sk_x", environment="production")
    await client.manage.secrets.list()
    await client.admin.users.search(search="ada")
    assert wire.last.url.path == f"{AUTH}/users"


def test_realtime_channel_rules(wire, sk):
    sk.manage.realtime_channels.list()
    assert wire.last.url.path == f"{REALTIME}/realtime-channels"
    sk.manage.realtime_channels.create("chat:*", kind="presence", publish="signed_in", history=100)
    assert wire.last.method == "POST" and wire.json() == {
        "pattern": "chat:*", "kind": "presence", "subscribe": "authenticated", "publish": "signed_in", "presence": True, "history": 100,
        "message_size_limit": 0, "publish_rate_limit": 0, "subscription_limit": 0, "retention_seconds": 0, "description": "",
    }
    sk.manage.realtime_channels.update("c1", history=10, presence=False)
    assert wire.last.method == "PATCH" and wire.last.url.path == f"{REALTIME}/realtime-channels/c1" and wire.json() == {"history": 10, "presence": False}
    sk.manage.realtime_channels.remove("c1")
    assert wire.last.method == "DELETE" and wire.last.url.path == f"{REALTIME}/realtime-channels/c1"


def test_dashboards(wire, sk):
    sk.manage.dashboards.create("sales", {"pages": [{"title": "Sales"}]}, title="Sales")
    assert wire.last.method == "POST" and wire.last.url.path == f"{OPS}/dashboards"
    assert wire.json() == {"name": "sales", "title": "Sales", "description": "", "definition": {"pages": [{"title": "Sales"}]}, "enabled": True}
    sk.manage.dashboards.update("d1", enabled=False)
    assert wire.last.method == "PATCH" and wire.json() == {"enabled": False}
    sk.manage.dashboards.publish("d1", public=True, publishable_key="pb_pk_12345678")
    assert wire.last.method == "PUT" and wire.last.url.path == f"{OPS}/dashboards/d1/publish" and wire.json() == {"public": True, "publishable_key": "pb_pk_12345678"}
    sk.manage.dashboards.publish("d1", public=False)
    assert wire.json() == {"public": False}
    sk.manage.dashboards.get_one("d1")
    sk.manage.dashboards.remove("d1")
    assert wire.last.method == "DELETE"


def test_key_scopes_and_token_profile_preview(wire, sk):
    sk.manage.keys.scopes()
    assert wire.last.url.path == "/platform/v1/key-scopes"
    sk.admin.insight.preview_token_profile({"name": "billing"}, "u1", org="acme")
    assert wire.last.method == "POST" and wire.last.url.path == f"{AUTH}/token-profiles/preview"
    assert wire.json() == {"profile": {"name": "billing"}, "user_id": "u1", "org": "acme"}


def test_privacy_requests_export_erase_and_list(wire, sk):
    sk.admin.users.export_data("u1")
    assert wire.last.method == "POST" and wire.last.url.path == f"{AUTH}/users/u1/privacy/export"
    sk.admin.users.erase_data("u1", confirm="a@b.io")
    assert wire.last.method == "POST" and wire.last.url.path == f"{AUTH}/users/u1/privacy/erase" and wire.json() == {"confirm": "a@b.io"}
    sk.admin.privacy.requests(limit=5)
    assert wire.last.method == "GET" and wire.last.url.path == f"{AUTH}/privacy/requests" and wire.query() == {"limit": "5"}
    assert sk.admin.privacy.prefix == AUTH


def test_machines_and_their_keys(wire, sk):
    sk.admin.machines.create(name="report-bot", kind="agent", roles=["reader"], app_metadata={"team": "ops"})
    assert wire.last.method == "POST" and wire.last.url.path == f"{AUTH}/machines"
    assert wire.json() == {"name": "report-bot", "kind": "agent", "description": "", "roles": ["reader"], "permissions": [], "app_metadata": {"team": "ops"}}
    sk.admin.machines.disable("m1")
    assert wire.last.method == "PATCH" and wire.last.url.path == f"{AUTH}/machines/m1" and wire.json() == {"disabled": True}
    sk.admin.machines.update("m1", clear_org=True)
    assert wire.json() == {"org": None}
    sk.admin.machines.create_key("m1", name="prod", scopes=["orders:*"], expires_in_days=30)
    assert wire.last.url.path == f"{AUTH}/machines/m1/keys" and wire.json() == {"name": "prod", "scopes": ["orders:*"], "expires_in_days": 30}
    sk.admin.machines.revoke_key("m1", "k1")
    assert wire.last.method == "DELETE" and wire.last.url.path == f"{AUTH}/machines/m1/keys/k1"
