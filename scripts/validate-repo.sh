#!/usr/bin/env bash
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"
STRICT=0
CHANGED_BASE=""
if [[ "${1:-}" == "--strict" ]]; then
  STRICT=1
  shift
fi
if [[ "${1:-}" == "--changed-base" && -n "${2:-}" ]]; then
  CHANGED_BASE="$2"
  shift 2
fi
if [[ $# -gt 0 ]]; then
  echo "Usage: $0 [--strict] [--changed-base GIT_REVISION]" >&2
  exit 2
fi

run_optional_check() {
  local tool="$1"
  shift
  if command -v "$tool" >/dev/null 2>&1; then
    "$@"
  elif (( STRICT )); then
    echo "FAIL: $tool is unavailable." >&2
    return 1
  else
    echo "WARN: $tool is unavailable; check skipped." >&2
  fi
}

echo "Compiling Python helpers..."
python3 -m compileall -q scripts
python3 scripts/sync-publication-reader.py --check

echo "Checking generated Mylar source pins..."
python3 -B -m unittest discover -s scripts/tests -p test_refresh_mylar_pins.py
python3 scripts/refresh-mylar-pins.py --check
python3 -B -m unittest discover -s stacks/mylar3/config -p test_source_trust.py

echo "Checking native source-copy contracts..."
python3 -B -m unittest discover -s stacks/mylar3/config -p test_import_api_copy.py
python3 -B -m unittest discover -s stacks/mylar3/config -p test_standalone_gate.py
python3 -B -m unittest discover -s stacks/mylar3/config -p test_tagger_python_runtime.py
python3 -B -m unittest discover -s stacks/mylar3/config -p test_authenticated_standalone_copy.py
python3 -B -m unittest discover -s stacks/komga/effective_scope -p test_target_runner.py
python3 -B -m unittest discover -s stacks/woodpecker-ci/upgrade -p test_woodpecker_upgrade.py

echo "Parsing Compose YAML..."
python3 scripts/ci-parse-composes.py

echo "Rendering Compose configurations..."
compose_args=()
if [[ -n "$CHANGED_BASE" ]]; then
  compose_args+=(--changed-base "$CHANGED_BASE")
fi
python3 scripts/validate-compose-config.py "${compose_args[@]}"

echo "Auditing stack preparation scripts..."
python3 scripts/audit-prepare-scripts.py
python3 -B -m unittest discover -s stacks/infisical -p test_pilot.py
python3 -m unittest discover -s scripts/tests -p test_prepare_storage.py
python3 -B -m unittest discover -s scripts/tests -p test_librarr_contract.py
python3 -B -m unittest discover -s scripts/tests -p test_librarr_supplement.py
python3 -B -m unittest discover -s scripts/tests -p test_compose_inputs.py
python3 -B -m unittest discover -s scripts/tests -p test_restic_source_snapshot.py
python3 -B -m unittest discover -s stacks/librarr/flood-adapter -p 'test_*.py'
python3 -B -m unittest discover -s stacks/librarr/nzbget-adapter -p 'test_*.py'
python3 -B -m unittest discover -s scripts/tests -p test_copyparty_contract.py
python3 -m unittest discover -s scripts/tests -p test_added_stack_preparation.py
python3 -m unittest discover -s scripts/tests -p test_gotify_notifications.py
python3 -m unittest discover -s scripts/tests -p test_mirror_sync.py
python3 -m unittest discover -s scripts/tests -p test_restic_retention.py
python3 -m unittest discover -s scripts/tests -p test_optional_stack_overrides.py
python3 -B -m unittest discover -s scripts/tests -p test_reader_egress.py
python3 -B -m unittest discover -s scripts/tests -p test_caddy_h1_transport.py
python3 -B -m unittest discover -s scripts/tests -p "test_calibre*.py"
python3 -B -m unittest discover -s stacks/kavita/providers -p "test_*.py"
python3 -B -m unittest discover -s stacks/kavita/independent -p "test_*.py"
python3 -B -m unittest discover -s scripts/tests -p test_library_artwork.py
python3 -B -m unittest discover -s stacks/dispatcharr/helpers -p "test_*.py"
python3 -B -m unittest discover -s stacks/dispatcharr/maintenance -p "test_*.py"
python3 -B -m unittest discover -s stacks/prometheus/uptime -p "test_*.py"
python3 -B -m unittest discover -s stacks/node-exporter/container-health -p "test_*.py"
python3 -m unittest discover -s scripts/tests -p test_paperless_storage.py
python3 -m unittest discover -s scripts/tests -p test_immich_storage.py
python3 -m unittest discover -s scripts/tests -p test_paperclip_seccomp.py
python3 -m unittest discover -s stacks/nzbget/scripts/UnpackMusicTar -p test_main.py

echo "Auditing stack metadata..."
python3 scripts/audit-stack-metadata.py

echo "Auditing repository hygiene..."
python3 scripts/audit-repo-hygiene.py

echo "Checking portable native CI contracts..."
python3 -B -m unittest discover -s scripts/tests -p test_native_ci.py
python3 -B -m unittest discover -s scripts/tests -p test_ail_pystemon_runtime.py

echo "Validating dependency update configuration..."
python3 scripts/validate-dependency-config.py
python3 -B -m unittest discover -s scripts/tests -p test_dependency_config.py
python3 -B -m unittest discover -s scripts/tests -p test_ci_custom_images.py
python3 -B -m unittest discover -s scripts/tests -p test_private_comic_controls.py
python3 -B -m unittest discover -s stacks/netexec -p test_pin_dependencies.py
python3 -B -m unittest discover -s stacks/ghunt -p 'test_*.py'

echo "Checking generated documentation..."
python3 scripts/build-stack-catalog.py --check
python3 scripts/build-topology.py --check
python3 scripts/validate-topology-artifacts.py
python3 scripts/build-pages-site.py --check
python3 scripts/validate-pages-site.py
run_optional_check node node --check site/public/search.js
run_optional_check node node --test stacks/mylar3/config/test_ddl_queue_ui.mjs

echo "Checking YAML style..."
mapfile -t yaml_files < <(git ls-files '*.yaml' '*.yml' | while read -r file; do
  [[ -f "$file" ]] && printf '%s\n' "$file"
done)
run_optional_check yamllint yamllint -c .yamllint.yml "${yaml_files[@]}"

echo "Checking Markdown style..."
mapfile -t markdown_files < <(git ls-files '*.md' | while read -r file; do
  [[ -f "$file" ]] && printf '%s\n' "$file"
done)
if command -v node >/dev/null 2>&1 &&
   node --input-type=module -e "import.meta.resolve('markdownlint/promise')" >/dev/null 2>&1; then
  node --test scripts/test-lint-markdown.mjs
  node scripts/lint-markdown.mjs --config .markdownlint.json "${markdown_files[@]}"
elif (( STRICT )); then
  echo "FAIL: locked markdownlint is unavailable; run npm ci." >&2
  exit 1
else
  echo "WARN: locked markdownlint is unavailable; check skipped." >&2
fi

echo "Checking repository shell helpers..."
mapfile -t shell_files < <(git ls-files '*.sh' | while read -r file; do
  [[ -f "$file" && "$file" != .specify/* ]] && printf '%s\n' "$file"
done)
run_optional_check shellcheck shellcheck -S warning "${shell_files[@]}"

echo "Repository validation passed."
