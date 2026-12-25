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
