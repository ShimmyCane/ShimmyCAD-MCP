"""The release record must still fail for a zip that went missing or changed without being named."""

import hashlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "security"))
import hash_check  # noqa: E402


@pytest.fixture
def project(tmp_path, monkeypatch):
    (tmp_path / "downloads" / "Archive").mkdir(parents=True)
    (tmp_path / "security").mkdir()
    monkeypatch.setattr(hash_check, "ROOT", tmp_path)
    monkeypatch.setattr(hash_check, "RECORD", tmp_path / "security" / "HASH_CHECK.md")
    monkeypatch.setattr(hash_check, "published_files", lambda: [])
    for version in ("1.0.0", "1.1.0"):
        (tmp_path / "downloads" / f"ShimmyCAD-MCP-{version}.zip").write_bytes(version.encode())
    hash_check.update()
    return tmp_path / "downloads"


def move(downloads, version):
    name = f"ShimmyCAD-MCP-{version}.zip"
    (downloads / name).rename(downloads / "Archive" / name)
    return downloads / "Archive" / name


def test_a_moved_zip_fails_until_it_is_named(project):
    move(project, "1.0.0")
    assert any("1.0.0" in p and "missing" in p for p in hash_check.check_releases())
    with pytest.raises(SystemExit, match="missing"):
        hash_check.update()
    hash_check.update(archived=("1.0.0",))
    assert hash_check.check_releases() == []
    recorded, _ = hash_check.read_record()
    assert recorded["1.0.0"]["status"] == "not retained"
    assert recorded["1.0.0"]["sha"] == hashlib.sha256(b"1.0.0").hexdigest()


def test_naming_one_version_does_not_excuse_another(project):
    move(project, "1.0.0")
    move(project, "1.1.0")
    with pytest.raises(SystemExit, match="1.1.0 zip is missing"):
        hash_check.update(archived=("1.0.0",))


@pytest.mark.parametrize("damage, reason", [
    (lambda copy: copy.write_bytes(b"changed"), "NOT the recorded file"),
    (lambda copy: copy.unlink(), "no copy"),
])
def test_the_archived_copy_must_be_the_recorded_file(project, damage, reason):
    damage(move(project, "1.0.0"))
    with pytest.raises(SystemExit, match=reason):
        hash_check.update(archived=("1.0.0",))


@pytest.mark.parametrize("version, reason", [("9.9.9", "not in the record"), ("1.1.0", "still in downloads")])
def test_only_a_recorded_release_that_left_can_be_archived(project, version, reason):
    with pytest.raises(SystemExit, match=reason):
        hash_check.update(archived=(version,))
