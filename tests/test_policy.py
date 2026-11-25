import math
from pathlib import Path

import pytest

from shimmy_acad import policy
from shimmy_acad.policy import PolicyError


def test_layer_name_ok():
    assert policy.validate_layer_name("A-WALL-DIMS") == "A-WALL-DIMS"


@pytest.mark.parametrize("bad", ["", "   ", "a<b", "a>b", "a/b", "a\\b", 'a"b', "a:b", "a;b", "a?b", "a*b", "a|b", "a=b", "a`b"])
def test_layer_name_rejects_forbidden(bad):
    with pytest.raises(PolicyError):
        policy.validate_layer_name(bad)


def test_layer_name_too_long():
    with pytest.raises(PolicyError):
        policy.validate_layer_name("x" * 256)


@pytest.mark.parametrize("value", [1, 7, 255])
def test_color_index_valid(value):
    assert policy.validate_color_index(value, allow_zero=False) == value


@pytest.mark.parametrize("value", [0, 256, -1])
def test_color_index_invalid_without_zero(value):
    with pytest.raises(PolicyError):
        policy.validate_color_index(value, allow_zero=False)


def test_color_index_zero_allowed_for_entities():
    assert policy.validate_color_index(0, allow_zero=True) == 0


def test_color_index_rejects_bool_and_float():
    with pytest.raises(PolicyError):
        policy.validate_color_index(True, allow_zero=False)
    with pytest.raises(PolicyError):
        policy.validate_color_index(2.0, allow_zero=False)


@pytest.mark.parametrize("value", [0, 13, 25, 100, 211])
def test_lineweight_standard_values(value):
    assert policy.validate_lineweight(value) == value


@pytest.mark.parametrize("value", [1, 12, 26, 999])
def test_lineweight_rejects_nonstandard(value):
    with pytest.raises(PolicyError):
        policy.validate_lineweight(value)


def test_point_2d_and_3d():
    assert policy.validate_point([1, 2], "p") == [1.0, 2.0]
    assert policy.validate_point((1, 2, 3), "p") == [1.0, 2.0, 3.0]


@pytest.mark.parametrize("bad", [[1], [1, 2, 3, 4], [1, "2"], [1, math.nan], [math.inf, 0], "12"])
def test_point_rejects_bad(bad):
    with pytest.raises(PolicyError):
        policy.validate_point(bad, "p")


def test_vertices_with_bulge():
    out = policy.validate_vertices([[0, 0], [10, 0, 0.5], [10, 10]])
    assert out == [[0.0, 0.0], [10.0, 0.0, 0.5], [10.0, 10.0]]


def test_vertices_need_two():
    with pytest.raises(PolicyError):
        policy.validate_vertices([[0, 0]])


def test_vertices_bad_bulge():
    with pytest.raises(PolicyError):
        policy.validate_vertices([[0, 0], [1, 1, math.nan]])


def test_entity_type():
    assert policy.validate_entity_type("LINE") == "line"
    assert policy.validate_entity_type(None) is None
    with pytest.raises(PolicyError):
        policy.validate_entity_type("wall")


def test_limit_is_clamped():
    assert policy.validate_limit(0) == 1
    assert policy.validate_limit(10_000) == policy.MAX_LIST_LIMIT
    assert policy.validate_limit(50) == 50


def test_dwg_path_must_be_absolute(tmp_path):
    with pytest.raises(PolicyError) as exc:
        policy.check_dwg_path("relative/plan.dwg", must_exist=False, confirm_outside_root=False, roots=[tmp_path])
    assert exc.value.code == "bad_request"


def test_dwg_path_must_be_dwg(tmp_path):
    with pytest.raises(PolicyError):
        policy.check_dwg_path(str(tmp_path / "plan.dxf"), must_exist=False, confirm_outside_root=False, roots=[tmp_path])


def test_dwg_inside_root_is_allowed(tmp_path):
    target = tmp_path / "test.DWG"
    result = policy.check_dwg_path(str(target), must_exist=False, confirm_outside_root=False, roots=[tmp_path])
    assert result == target.resolve()


def test_dwg_outside_root_needs_confirmation(tmp_path):
    root = tmp_path / "allowed"
    root.mkdir()
    outside = tmp_path / "elsewhere" / "plan.dwg"
    with pytest.raises(PolicyError) as exc:
        policy.check_dwg_path(str(outside), must_exist=False, confirm_outside_root=False, roots=[root])
    assert exc.value.code == "outside_allowed_folders"
    # With the user's confirmation the same path passes.
    assert policy.check_dwg_path(str(outside), must_exist=False, confirm_outside_root=True, roots=[root]) == outside.resolve()


def test_dwg_must_exist_for_open(tmp_path):
    with pytest.raises(PolicyError) as exc:
        policy.check_dwg_path(str(tmp_path / "missing.dwg"), must_exist=True, confirm_outside_root=False, roots=[tmp_path])
    assert exc.value.code == "not_found"


def test_dotdot_cannot_escape_root(tmp_path):
    root = tmp_path / "allowed"
    root.mkdir()
    sneaky = str(root / ".." / "outside.dwg")
    with pytest.raises(PolicyError) as exc:
        policy.check_dwg_path(sneaky, must_exist=False, confirm_outside_root=False, roots=[root])
    assert exc.value.code == "outside_allowed_folders"


def test_extra_roots_from_env(monkeypatch, tmp_path):
    monkeypatch.setenv("SHIMMY_ALLOWED_ROOTS", f'"{tmp_path}";  ')
    roots = policy.allowed_roots()
    assert tmp_path.resolve() in roots
    assert policy.project_root().resolve() in roots


def test_project_root_is_project_folder():
    assert (policy.project_root() / "pyproject.toml").is_file()
