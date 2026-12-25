"""``pb.manage``: the management plane of this project, with the project's secret key (``pb_sk_…``).

    pb = Pawabase(url, "pb_sk_…", project=project)
    pb.manage.secrets.set("STRIPE_KEY", "sk_live_…")
    pb.manage.agents.run("support", "How do I reset a password?")
"""

from __future__ import annotations

from typing import Any

from .access import Domains, Keys, Secrets
from .agents import AgentRuns, Agents, Connections, KnowledgeBases
from .ai import Ai
from .automation import Events, Flows, InboundHooks, Jobs, Schedules, Subscriptions, Webhooks
from .data import Database, Policies, Resources, Routes, Schema, Schemas
from .files import Buckets, Cache
from .lifecycle import Environments
from .mail import Mail, MailTemplates
from .observe import Alarms, Health, Observability, StatusPage
from .realtime import Dashboards, RealtimeChannels

__all__ = ["Manage"]

SERVICES: dict[str, type] = {
    # data
    "resources": Resources, "schema": Schema, "policies": Policies, "schemas": Schemas, "routes": Routes,
    "database": Database,
    # automation
    "flows": Flows, "schedules": Schedules, "subscriptions": Subscriptions, "events": Events, "webhooks": Webhooks,
    "inbound_hooks": InboundHooks, "jobs": Jobs,
    # files and mail
    "buckets": Buckets, "cache": Cache, "mail": Mail, "mail_templates": MailTemplates,
    # realtime and dashboards
    "realtime_channels": RealtimeChannels, "dashboards": Dashboards,
    # access
    "keys": Keys, "secrets": Secrets, "domains": Domains,
    # observe
    "observability": Observability, "alarms": Alarms, "status_page": StatusPage, "health": Health,
    # ai
    "ai": Ai, "agents": Agents, "agent_runs": AgentRuns, "knowledge_bases": KnowledgeBases, "connections": Connections,
    # lifecycle
    "environments": Environments,
}


class Manage:
    """Every management service as an attribute. Built once per client; :meth:`environment` re-binds them to another environment."""

    resources: Resources
    schema: Schema
    policies: Policies
    schemas: Schemas
    routes: Routes
    database: Database
    flows: Flows
    schedules: Schedules
    subscriptions: Subscriptions
    events: Events
    webhooks: Webhooks
    inbound_hooks: InboundHooks
    jobs: Jobs
    buckets: Buckets
    cache: Cache
    mail: Mail
    mail_templates: MailTemplates
    realtime_channels: RealtimeChannels
    dashboards: Dashboards
    keys: Keys
    secrets: Secrets
    domains: Domains
    observability: Observability
    alarms: Alarms
    status_page: StatusPage
    health: Health
    ai: Ai
    agents: Agents
    agent_runs: AgentRuns
    knowledge_bases: KnowledgeBases
    connections: Connections
    environments: Environments

    def __init__(self, client: Any, environment: str | None = None) -> None:
        self._client = client
        self._environment = environment
        for name, service in SERVICES.items():
            setattr(self, name, service(client, environment))

    def environment(self, name: str) -> Manage:
        """The same services for environment *name*."""
        return Manage(self._client, name)
