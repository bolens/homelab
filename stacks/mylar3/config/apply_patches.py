"""Apply checked native adapters in dependency order; no live configuration access."""

from pathlib import Path
import subprocess
import sys

PATCHES = (
    "patch_ddl_status",
    "patch_ddl_responses",
    "patch_ddl_exhaustion",
    "patch_tagger_timeout",
    "patch_ddl_mirror_retries",
    "patch_diagnostics_api",
    "patch_unnumbered_issues",
    "patch_ddl_resume",
    "patch_ddl_requeue",
    "patch_queue_progress",
    "patch_queue_control",
    "patch_search_cooldown",
    "patch_queue_views",
    "patch_pp_monitor",
    "patch_wide_layout",
    "patch_workflow",
    "patch_ddl_ui",
    "patch_postprocessing",
    "patch_ddl_schedule",
    "patch_queue_labels",
    "patch_series_preservation",
    "patch_pack_intake",
    "patch_database_transactions",
    "patch_file_matching",
    "patch_catalog_volumes",
    "patch_story_arcs",
    "patch_release_calendar",
    "patch_weekly_identity",
    "patch_tagger_handoff",
    "install_tagger_service",
    "patch_tagger_backend",
    "patch_media_writers",
    "patch_ddl_transport",
    "patch_global_events",
    "patch_converted_tagging",
    "patch_library_metadata",
    "patch_ddl_failover",
    "patch_getcomics_compat",
    "patch_comic_format_preference",
    "patch_prowlarr_identity",
    "patch_release_naming",
    "patch_publication_guard",
    "patch_ordinary_import_observation",
    "patch_retained_delivery_api",
    "patch_publication_startup",
    "patch_config_retention",
    "patch_publication_conversion",
    "patch_publication_reconcile",
    "patch_publication_derivative",
    "patch_combined_publication",
    "patch_publication_retained_standalone",
    "patch_ddl_status_retention",
    "patch_cache_admission",
    "patch_publication_reader_cohort",
    "patch_queue_admission",
    "patch_writer_turn",
)


def main(directory):
    for module in PATCHES:
        subprocess.run(
            [
                sys.executable,
                str(Path(__file__).with_name(module + ".py")),
                str(directory),
            ],
            check=True,
        )


if __name__ == "__main__":
    main(sys.argv[1])
