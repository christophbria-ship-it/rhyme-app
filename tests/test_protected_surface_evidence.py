"""Protected source/deployment inspection evidence, not a live release test."""
import json
from pathlib import Path

DOCS=Path(__file__).resolve().parents[1]/"docs"


def test_protected_surface_inspection_evidence_p309():
    d=json.loads((DOCS/"protected-surfaces-p309.json").read_text())
    dev,main,preview=(d[k] for k in ("development","main","preview"))
    assert len({dev["commit"],main["commit"],preview["commit"]})==3
    assert dev["working_tree_clean"] and main["workflow_succeeded"]
    assert main["primary_http"]==main["phone_http"]==main["primary_worker_http"]==main["phone_worker_http"]==200
    assert main["primary_version_deployed_and_observed"]!="8edb23ab0c40"
    assert preview["source_blob_matches"]==329 and not preview["source_blob_missing"] and not preview["source_blob_changed"]
    assert preview["app_assets_match_original_snapshot"]==preview["app_assets_match_local_site_source"]==282
    assert preview["local_archive_files"]==preview["site_reported_archive_files"]==283
    assert preview["site_active"] and preview["publication_succeeded"] and preview["local_packaging_commit_matches_site_saved_source"]
    assert preview["saved_versions"]==preview["saved_version_number"]==1
    assert preview["allowed_owner_matches_authenticated_user"] and preview["allowed_users"]==1
    assert not any(preview[k] for k in ("allowed_groups","allowed_editors","external_visitors","enabled_schedules"))
    assert preview["site_metadata_unchanged"] and not preview["live_private_app_content_reauthenticated"]
    assert not preview["archive_byte_hash_directly_comparable"]


def test_ongoing_protected_isolation_p329():
    d=json.loads((DOCS/"protected-isolation-p329.json").read_text())
    old=json.loads((DOCS/"protected-surfaces-p309.json").read_text())
    refs=d["ref_heads"]
    assert refs["refs/heads/main"]==old["main"]["commit"]
    assert refs["refs/heads/preview/chris-p199-20261224"]==old["preview"]["commit"]
    dev=refs["refs/heads/development/songwriter-acceptance-20261214"]
    assert d["development_commits_since_p309"][-1]==dev
    assert len(d["development_commits_since_p309"])==19
    assert len(set(d["development_commits_since_p309"]))==19
    assert d["development_clean"] and d["preview_package_clean"]
    assert d["pages_workflow_identical_to_main"] and not d["workflow_paths_changed_since_p309"]
    assert "push: { branches: [main] }" in (DOCS.parent/".github/workflows/pages.yml").read_text()
    assert d["main_workflow"]==[{"id":old["main"]["pages_workflow_run"],"name":"Deploy static site to GitHub Pages","status":"completed","conclusion":"success"}]
    for path,observations in d["production_http"].items():
        version=old["main"]["phone_version_deployed_and_observed"] if path.startswith("phone/") else old["main"]["primary_version_deployed_and_observed"]
        assert len(observations)==3 and all(r==observations[0] for r in observations)
        assert observations[0]["status"]==200 and observations[0]["version"]==version
        assert len(observations[0]["sha256"])==64 and observations[0]["bytes"]>0
    assert set(d["production_http"])=={"/","phone/","sw.js","phone/sw.js"}
    p=d["preview"]
    assert p["status"]=="active" and p["role"]=="owner" and p["access_mode"]=="custom"
    assert p["allowed_users"]==p["latest_version"]==p["total_saved_versions"]==1
    assert not any(p[k] for k in ("allowed_groups","allowed_editors","external_visitors","enabled_automations"))
    assert p["archive_files"]==old["preview"]["site_reported_archive_files"]
    assert p["deployment"]["status"]=="succeeded" and p["deployment"]["version_matches"]
    assert not d["private_page_authenticated_content_rechecked"]
