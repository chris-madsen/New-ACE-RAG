"""Checked boundaries shared by the two offline native CodeGraph probes."""
from importlib import import_module
import json
from pathlib import Path
from typing import Protocol, cast, runtime_checkable


def mapping(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError("Expected native object")
    result = cast(dict[object, object], value)
    if not all(isinstance(key, str) for key in result):
        raise ValueError("Expected native string keys")
    return cast(dict[str, object], result)


def items(value: object) -> list[object]:
    if not isinstance(value, list):
        raise ValueError("Expected native list")
    return cast(list[object], value)


def names(value: object) -> list[str]:
    result: list[str] = []
    for item in items(value):
        if not isinstance(item, str):
            raise ValueError("Expected native string list")
        result.append(item)
    return result


def write_profile(profile: Path, binary: Path, workspace: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    config = mapping(cast(object, json.loads((root / "profiles/native-codegraph.yaml").read_text())))
    server = mapping(mapping(config["mcp_servers"])["codegraph"])
    server["command"], server["cwd"] = str(binary), str(workspace)
    server["args"] = [str(workspace) if item == "@WORKSPACE@" else item for item in names(server["args"])]
    (profile / "config.yaml").write_text(json.dumps(config))


@runtime_checkable
class NativeDiscovery(Protocol):
    def discover_mcp_tools(self) -> object: ...


@runtime_checkable
class NativeLifecycle(Protocol):
    def shutdown_mcp_servers(self) -> object: ...


@runtime_checkable
class NativeRegistry(Protocol):
    def dispatch(self, name: str, args: dict[str, str]) -> object: ...


@runtime_checkable
class NativeDefinitions(Protocol):
    def get_tool_definitions(self, *, quiet_mode: bool, skip_tool_search_assembly: bool) -> object: ...


def native_mcp() -> tuple[NativeDiscovery, NativeLifecycle, NativeRegistry]:
    discovery = import_module("tools.mcp_tool_discovery")
    lifecycle = import_module("tools.mcp_tool_lifecycle")
    registry = cast(object, getattr(import_module("tools.registry"), "registry", None))
    if (not isinstance(discovery, NativeDiscovery) or not isinstance(lifecycle, NativeLifecycle)
            or not isinstance(registry, NativeRegistry)):
        raise RuntimeError("Pinned native MCP interface unavailable")
    return discovery, lifecycle, registry


def native_tool_names() -> set[str]:
    model_tools = import_module("model_tools")
    if not isinstance(model_tools, NativeDefinitions):
        raise RuntimeError("Pinned native tool definitions unavailable")
    definitions = model_tools.get_tool_definitions(quiet_mode=True, skip_tool_search_assembly=True)
    return set(names([mapping(mapping(item)["function"])["name"] for item in items(definitions)]))


def explore_payload(raw: object) -> tuple[dict[str, object], str]:
    payload = mapping(cast(object, json.loads(raw)) if isinstance(raw, str) else raw)
    content = payload.get("result")
    if payload.get("error") or not isinstance(content, str):
        raise RuntimeError("Native MCP invocation failed")
    return payload, content
