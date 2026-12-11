"""Explicitly registered callables only; no code/SQL evaluation or autonomous loops."""

import asyncio
import inspect
import re
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass, replace
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError as SchemaValidationError

from shared.common.exception.errors import (
    AppError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ToolExecutionError,
    ValidationError,
)


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    handler: Callable[..., Any]
    parameters: dict[str, Any]
    module: str = "shared"
    agents: tuple[str, ...] = ()


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, ToolSpec] = {}

    def register(
        self,
        name: str,
        description: str = "",
        parameters: dict | None = None,
        *,
        module: str = "shared",
        agents: tuple[str, ...] = (),
    ) -> Callable:
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", name):
            raise ValueError("Tool name must be snake_case, <=64 characters")
        schema = deepcopy(
            parameters
            if parameters is not None
            else {"type": "object", "properties": {}, "additionalProperties": False}
        )
        Draft202012Validator.check_schema(schema)
        if schema.get("type") != "object":
            raise ValueError("Tool parameters must describe an object")
        if module != "shared" and not name.startswith(module + "_"):
            raise ValueError("Module tools must use the module_ name prefix")

        def decorator(func):
            if name in self._tools:
                raise ConflictError("工具名称已注册")
            self._tools[name] = ToolSpec(
                name,
                description or (func.__doc__ or "").strip().split("\n")[0],
                func,
                schema,
                module,
                tuple(agents),
            )
            return func

        return decorator

    def get(self, name):
        if name not in self._tools:
            raise NotFoundError("工具未注册")
        return replace(self._tools[name], parameters=deepcopy(self._tools[name].parameters))

    def list_tools(self, *, module=None, agent=None):
        return [
            replace(t, parameters=deepcopy(t.parameters))
            for t in self._tools.values()
            if (module is None or t.module == module) and (not t.agents or agent in t.agents)
        ]

    def schemas(self, *, module=None, agent=None):
        return [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters,
                },
            }
            for t in self.list_tools(module=module, agent=agent)
        ]

    async def execute(self, name, arguments: dict, *, module=None, agent=None, allowed_tools=None):
        spec = self.get(name)
        if (
            (module is not None and spec.module != module)
            or (spec.agents and agent not in spec.agents)
            or (allowed_tools is not None and name not in allowed_tools)
        ):
            raise ForbiddenError("工具不在允许范围内")
        try:
            Draft202012Validator(spec.parameters).validate(arguments)
            inspect.signature(spec.handler).bind(**arguments)
        except (SchemaValidationError, TypeError) as exc:
            raise ValidationError("工具参数无效") from exc
        try:
            if inspect.iscoroutinefunction(spec.handler):
                return await spec.handler(**arguments)
            result = await asyncio.to_thread(spec.handler, **arguments)
            return await result if inspect.isawaitable(result) else result
        except Exception as exc:
            raise ToolExecutionError() from exc

    async def invoke(self, name: str, **kwargs):
        return await self.execute(name, kwargs)

    async def invoke_safe(self, name, arguments, **scope):
        try:
            return {"ok": True, "data": await self.execute(name, arguments, **scope)}
        except AppError as exc:
            return {"ok": False, "error": {"code": exc.code, "message": exc.message}}


tool_registry = ToolRegistry()


def tool(name: str, description: str = "", parameters: dict | None = None, **scope):
    return tool_registry.register(name, description, parameters, **scope)


__all__ = ["ToolRegistry", "ToolSpec", "tool", "tool_registry", "AppError"]
