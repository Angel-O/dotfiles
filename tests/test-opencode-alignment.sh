#!/usr/bin/env bash
set -euo pipefail

source_dir=${SOURCE_DIR:-$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)}
command_file=$source_dir/.opencode/commands/align-portable-config.md

test -f "$command_file"
grep -Fxq 'agent: orchestrator' <(sed -n '1,5p' "$command_file")

grep -Fqx '.opencode' "$source_dir/.chezmoiignore"
grep -Fqx '.opencode/**' "$source_dir/.chezmoiignore"

cache=${CHEZMOI_TEST_CACHE:-${TMPDIR:-/tmp}/dotfiles-opencode-alignment-cache}
managed=$(chezmoi managed \
  --source "$source_dir" \
  --config "$source_dir/tests/fixtures/personal.toml" \
  --cache "$cache" \
  --exclude externals \
  --include files)
if printf '%s\n' "$managed" | grep -Fq '.opencode/commands/align-portable-config.md'; then
  printf 'project-local command must not be managed by chezmoi\n' >&2
  exit 1
fi
