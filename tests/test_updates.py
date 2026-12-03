"""Update check: manifest reading, choosing a newer release, checking a download, and unsafe zip names.
No network: the download tests replace the opener with a local byte string."""

import hashlib
import io

import pytest

from shimmy_acad import updates


def entry(version, channel="stable", data=b"zip-bytes"):
    return {"version": version, "channel": channel, "zip_url": f"https://example.invalid/{version}.zip",
            "size": len(data), "sha256": hashlib.sha256(data).hexdigest(), "published": "2026-11-28"}


def manifest(*entries):
    return {"schema": 1, "releases": list(entries)}


def test_versions_compare_as_numbers_not_text():
    assert updates.parse_version("0.10.0") > updates.parse_version("0.9.9")
    with pytest.raises(updates.UpdateError):
        updates.parse_version("0.2")


def test_a_stable_user_is_not_offered_an_experimental_release():
    releases = updates.load_manifest(manifest(entry("0.2.4"), entry("0.3.0", channel="experimental")))
    assert [r.version for r in updates.newer_releases(releases, "0.2.3", "stable")] == ["0.2.4"]
    assert [r.version for r in updates.newer_releases(releases, "0.2.3", "experimental")] == ["0.3.0", "0.2.4"]


def test_nothing_is_offered_when_the_running_version_is_current():
    releases = updates.load_manifest(manifest(entry("0.2.3")))
    assert updates.newer_releases(releases, "0.2.3") == []


def test_a_manifest_with_a_bad_entry_is_refused_whole():
    bad = entry("0.2.4")
    bad["sha256"] = "not-a-hash"
    with pytest.raises(updates.UpdateError, match="SHA-256"):
        updates.load_manifest(manifest(entry("0.2.3"), bad))


def test_urls_must_be_https():
    bad = entry("0.2.4")
    bad["zip_url"] = "http://example.invalid/x.zip"
    with pytest.raises(updates.UpdateError, match="https"):
        updates.load_manifest(manifest(bad))


def test_an_unknown_schema_is_refused():
    with pytest.raises(updates.UpdateError, match="schema"):
        updates.load_manifest({"schema": 2, "releases": []})


def test_a_matching_file_passes_and_a_changed_one_fails(tmp_path):
    data = b"the release zip"
    release = updates.load_manifest(manifest(entry("0.2.4", data=data)))[0]
    good = tmp_path / "good.zip"
    good.write_bytes(data)
    updates.verify_file(good, release)  # no exception
    bad = tmp_path / "bad.zip"
    bad.write_bytes(b"the release zif")  # same size, one byte changed
    with pytest.raises(updates.UpdateError, match="SHA-256"):
        updates.verify_file(bad, release)


def test_a_short_file_fails_on_size_first(tmp_path):
    release = updates.load_manifest(manifest(entry("0.2.4", data=b"full zip")))[0]
    short = tmp_path / "short.zip"
    short.write_bytes(b"full")
    with pytest.raises(updates.UpdateError, match="size"):
        updates.verify_file(short, release)


@pytest.mark.parametrize("names", [["../evil.dll"], ["C:/Windows/x.dll"], ["/etc/passwd"], ["a/..\\..\\b"]])
def test_unsafe_zip_names_are_found(names):
    assert updates.check_zip_members(names)


def test_normal_zip_names_pass():
    assert updates.check_zip_members(["ShimmyBridge/ShimmyBridge.dll", "server/run.py"]) == []


class FakeResponse(io.BytesIO):
    def __init__(self, data, url):
        super().__init__(data)
        self._url = url

    def geturl(self):
        return self._url

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_download_saves_under_the_version_and_verifies(tmp_path, monkeypatch):
    data = b"zip-bytes"
    release = updates.load_manifest(manifest(entry("0.2.4", data=data)))[0]
    monkeypatch.setattr(updates, "_open", lambda url, timeout: FakeResponse(data, url))
    target = updates.download(release, tmp_path)
    assert target == tmp_path / "0.2.4" / "ShimmyCAD-MCP-0.2.4.zip"
    assert target.read_bytes() == data
    assert not list((tmp_path / "0.2.4").glob("*.part"))


def test_a_bad_download_is_deleted(tmp_path, monkeypatch):
    release = updates.load_manifest(manifest(entry("0.2.4", data=b"zip-bytes")))[0]
    monkeypatch.setattr(updates, "_open", lambda url, timeout: FakeResponse(b"zip-bytEs", url))
    with pytest.raises(updates.UpdateError, match="SHA-256"):
        updates.download(release, tmp_path)
    assert not (tmp_path / "0.2.4" / "ShimmyCAD-MCP-0.2.4.zip").exists()
    assert not list((tmp_path / "0.2.4").glob("*.part"))


def test_a_redirect_to_plain_http_is_refused(tmp_path, monkeypatch):
    data = b"zip-bytes"
    release = updates.load_manifest(manifest(entry("0.2.4", data=data)))[0]
    monkeypatch.setattr(updates, "_open", lambda url, timeout: FakeResponse(data, "http://elsewhere.invalid/x"))
    with pytest.raises(updates.UpdateError, match="https"):
        updates.download(release, tmp_path)


def test_fetch_refuses_a_plain_http_list():
    with pytest.raises(updates.UpdateError, match="https"):
        updates.fetch_manifest("http://example.invalid/releases.json")
