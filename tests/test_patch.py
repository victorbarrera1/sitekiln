import pytest

from sitekiln.patch import PatchError, apply_patch, parse_pointer, resolve

DOC = {"a": {"b": [1, 2, 3], "c/d": "x", "e~f": "y"}, "z": None}


def test_pointer_escaping():
    assert parse_pointer("/a/c~1d") == ["a", "c/d"]
    assert resolve(DOC, "/a/e~0f") == "y"
    assert resolve(DOC, "") is DOC


def test_original_is_not_modified():
    apply_patch(DOC, [{"op": "remove", "path": "/a"}])
    assert "a" in DOC


@pytest.mark.parametrize(
    "op,expected",
    [
        ({"op": "add", "path": "/a/b/1", "value": 9}, [1, 9, 2, 3]),
        ({"op": "add", "path": "/a/b/-", "value": 9}, [1, 2, 3, 9]),
        ({"op": "remove", "path": "/a/b/0"}, [2, 3]),
        ({"op": "replace", "path": "/a/b/2", "value": 0}, [1, 2, 0]),
        ({"op": "move", "from": "/a/b/0", "path": "/a/b/2"}, [2, 3, 1]),
        ({"op": "copy", "from": "/a/b/0", "path": "/a/b/0"}, [1, 1, 2, 3]),
    ],
)
def test_array_operations(op, expected):
    assert apply_patch(DOC, [op])["a"]["b"] == expected


def test_object_operations():
    out = apply_patch(
        DOC,
        [
            {"op": "add", "path": "/new", "value": {"k": 1}},
            {"op": "replace", "path": "/z", "value": 5},
            {"op": "test", "path": "/z", "value": 5},
            {"op": "move", "from": "/new", "path": "/moved"},
        ],
    )
    assert out["moved"] == {"k": 1} and out["z"] == 5 and "new" not in out


@pytest.mark.parametrize(
    "ops",
    [
        [{"op": "test", "path": "/z", "value": 1}],
        [{"op": "remove", "path": "/missing"}],
        [{"op": "replace", "path": "/missing", "value": 1}],
        [{"op": "add", "path": "/a/b/9", "value": 1}],
        [{"op": "add", "path": "/a/b/01", "value": 1}],
        [{"op": "jump", "path": "/a"}],
        [{"op": "add", "path": "/a"}],
        [{"op": "move", "from": "/a", "path": "/a/x"}],
        {"op": "add"},
    ],
)
def test_invalid_patches(ops):
    with pytest.raises(PatchError):
        apply_patch(DOC, ops)


def test_replace_keeps_key_order():
    out = apply_patch({"a": 1, "b": 2, "c": 3}, [{"op": "replace", "path": "/a", "value": 9}])
    assert list(out) == ["a", "b", "c"]
