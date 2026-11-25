"""Serialize persistent deployment changes, including disconnected HTTP callers."""

import asyncio
from dataclasses import asdict

from ..domain.deployments import Deployment


class Administration:
    def __init__(self, manager, settings, shared=False):
        self.manager, self.settings = manager, settings
        self.shared = shared
        self.lock = asyncio.Lock()
        self.tasks = set()

    async def change(self, action, value):
        task = asyncio.create_task(self._change(action, value))
        self.tasks.add(task)
        def settled(done):
            self.tasks.discard(done)
            if not done.cancelled():
                done.exception()
        task.add_done_callback(settled)
        try:
            return await asyncio.shield(task)
        finally:
            if task.done():
                self.tasks.discard(task)

    async def _change(self, action, value):
        async with self.lock:
            data = self.settings.data
            entries = {item["name"]: item for item in data["deployments"]}
            default = data["default"]
            if action in {"save", "deploy"}:
                if not isinstance(value, dict) or "python" in value:
                    raise ValueError("executable paths are configured locally, not over HTTP")
                # Preserve an operator-configured interpreter when editing that deployment.
                value = dict(value)
                previous = entries.get(value.get("name"), {})
                if previous.get("python") and not value.get("runtime") and previous.get("model") == value.get("model"):
                    value["python"] = previous["python"]
                config = Deployment.parse(value)
                self.manager.validate(config)
                if action == "deploy" and not self.shared and default != config.name and any(
                    d.waiting or any(r.busy for r in d.replicas)
                    or d.state in {"preparing", "loading", "draining"}
                    for d in self.manager.deployments.values()
                ):
                    raise RuntimeError("cannot switch while loading or serving a session")
                entries[config.name] = asdict(config)
                default = config.name if action == "deploy" else default or config.name
            elif action == "delete":
                if value not in entries:
                    raise ValueError("unknown deployment")
                entries.pop(value)
                if default == value:
                    default = next(iter(entries), "")
            elif action == "default":
                if not isinstance(value, str):
                    raise ValueError("unknown deployment")
                if value not in entries:
                    config = await self.manager.catalog_config(value)
                    self.manager.validate(config)
                    entries[value] = asdict(config)
                if not self.shared and any(
                    d.waiting or any(r.busy for r in d.replicas)
                    or d.state in {"preparing", "loading", "draining"}
                    for d in self.manager.deployments.values()
                ):
                    raise RuntimeError("cannot switch while loading or serving a session")
                default = value
            else:
                raise ValueError("unknown operation")
            # Disk failure leaves the running configuration untouched.
            self.settings.save({"deployments": list(entries.values()), "default": default})
            desired = set(entries) if self.shared else {default} - {""}
            for name in list(self.manager.deployments):
                if name not in desired or (action in {"save", "deploy"} and name == config.name) or (
                    action == "default" and name == default and self.manager.deployments[name].state == "error"
                ):
                    await self.manager.unload(name)
            for name in entries:
                if name in desired and name not in self.manager.deployments:
                    await self.manager.deploy(Deployment.parse(entries[name]))
            self.manager.active = default
            return self.settings.public()

    async def close(self):
        tasks = list(self.tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
