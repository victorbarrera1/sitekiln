"""JSON Pointer (RFC 6901) and JSON Patch (RFC 6902), standard library only.

Edits to a site are expressed as JSON Patch operations against the spec. A
patch is small, reviewable in a diff, and either applies cleanly or not at all.
"""

from __future__ import annotations

import copy
from typing import Any

OPS = ("add", "remove", "replace", "move", "copy", "test")


class PatchError(ValueError):
    pass


def parse_pointer(pointer: str) -> list[str]:
    if pointer == "":
        return []
    if not pointer.startswith("/"):
        raise PatchError(f"JSON Pointer must start with '/': {pointer!r}")
    return [t.replace("~1", "/").replace("~0", "~") for t in pointer[1:].split("/")]


def _index(container: list, token: str, allow_end: bool) -> int:
    if token == "-" and allow_end:
        return len(container)
    if not token.isdigit() or (token != "0" and token.startswith("0")):
        raise PatchError(f"invalid array index {token!r}")
    i = int(token)
    limit = len(container) + (1 if allow_end else 0)
    if i >= limit:
        raise PatchError(f"array index {i} is out of range (length {len(container)})")
    return i


def resolve(doc: Any, pointer: str) -> Any:
    node = doc
    for token in parse_pointer(pointer):
        if isinstance(node, dict):
            if token not in node:
                raise PatchError(f"path {pointer!r} does not exist")
            node = node[token]
        elif isinstance(node, list):
            node = node[_index(node, token, allow_end=False)]
        else:
            raise PatchError(f"path {pointer!r} goes through a value that is not an object or array")
    return node


def _parent(doc: Any, pointer: str) -> tuple[Any, str]:
    tokens = parse_pointer(pointer)
    if not tokens:
        raise PatchError("this operation needs a path below the root")
    parent_ptr = "".join("/" + t.replace("~", "~0").replace("/", "~1") for t in tokens[:-1])
    return resolve(doc, parent_ptr), tokens[-1]


def _add(doc: Any, path: str, value: Any) -> Any:
    if path == "":
        return value
    parent, key = _parent(doc, path)
    if isinstance(parent, dict):
        parent[key] = value
    elif isinstance(parent, list):
        parent.insert(_index(parent, key, allow_end=True), value)
    else:
        raise PatchError(f"cannot add at {path!r}")
    return doc


def _remove(doc: Any, path: str) -> tuple[Any, Any]:
    parent, key = _parent(doc, path)
    if isinstance(parent, dict):
        if key not in parent:
            raise PatchError(f"path {path!r} does not exist")
        return doc, parent.pop(key)
    if isinstance(parent, list):
        return doc, parent.pop(_index(parent, key, allow_end=False))
    raise PatchError(f"cannot remove {path!r}")


def apply_patch(doc: Any, ops: list[dict[str, Any]]) -> Any:
    """Return a patched copy of ``doc``. The original is never modified."""
    if not isinstance(ops, list):
        raise PatchError("a JSON Patch must be a list of operations")
    result = copy.deepcopy(doc)
    for n, op in enumerate(ops):
        if not isinstance(op, dict) or op.get("op") not in OPS or "path" not in op:
            raise PatchError(f"operation {n} is not a valid JSON Patch operation: {op!r}")
        kind, path = op["op"], op["path"]
        try:
            if kind == "add":
                result = _add(result, path, copy.deepcopy(op["value"]))
            elif kind == "remove":
                result, _ = _remove(result, path)
            elif kind == "replace":
                resolve(result, path)
                if path == "":
                    result = copy.deepcopy(op["value"])
                else:
                    parent, key = _parent(result, path)
                    if isinstance(parent, list):
                        key = _index(parent, key, allow_end=False)
                    parent[key] = copy.deepcopy(op["value"])
            elif kind == "move":
                src = op["from"]
                if path.startswith(src + "/"):
                    raise PatchError("cannot move a value into one of its own children")
                result, value = _remove(result, src)
                result = _add(result, path, value)
            elif kind == "copy":
                result = _add(result, path, copy.deepcopy(resolve(result, op["from"])))
            elif kind == "test":
                if resolve(result, path) != op["value"]:
                    raise PatchError(f"test failed at {path!r}")
        except KeyError as exc:
            raise PatchError(f"operation {n} ({kind}) is missing {exc.args[0]!r}") from exc
    return result
