"""Serialize persistent deployment changes, including disconnected HTTP callers."""

import asyncio
from dataclasses import asdict

from ..domain.deployments import Deployment


class Administration:
    def __init__(self, manager, settings):
        self.manager, self.settings = manager, settings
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
            if action == "save":
                if not isinstance(value, dict) or "python" in value:
                    raise ValueError("executable paths are configured locally, not over HTTP")
                # Preserve an operator-configured interpreter when editing that deployment.
                value = dict(value)
                previous = entries.get(value.get("name"), {})
                if previous.get("python") and not value.get("runtime"):
                    value["python"] = previous["python"]
                config = Deployment.parse(value)
                self.manager.validate(config)
                entries[config.name] = asdict(config)
                default = default or config.name
            elif action == "delete":
                if value not in entries:
                    raise ValueError("unknown deployment")
                entries.pop(value)
                if default == value:
                    default = next(iter(entries), "")
            elif action == "default":
                if not isinstance(value, str) or value not in entries:
                    raise ValueError("unknown deployment")
                default = value
            else:
                raise ValueError("unknown operation")
            # Disk failure leaves the running configuration untouched.
            self.settings.save({"deployments": list(entries.values()), "default": default})
            if action == "save":
                if config.name in self.manager.deployments:
                    await self.manager.unload(config.name)
                await self.manager.deploy(config)
            elif action == "delete" and value in self.manager.deployments:
                await self.manager.unload(value)
            self.manager.active = default
            return self.settings.public()

    async def close(self):
        tasks = list(self.tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
