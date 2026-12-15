# Delegate sidebar renderer test

Run from the repository root with Bun 1.4.4. The test uses `@opentui/solid`
0.5.17 (`@opentui/core` 0.5.17) and `solid-js` 1.9.12. Both TSX files opt into
OpenTUI's JSX runtime with `/** @jsxImportSource @opentui/solid */`.

The following installs dependencies in a temporary directory and creates a
temporary repository-root `node_modules` symlink for module resolution. It
refuses to replace an existing `node_modules`, and cleanup removes only the
symlink it created:

```sh
set -eu
repo=$PWD
link="$repo/node_modules"
if [ -e "$link" ] || [ -L "$link" ]; then
  echo "Refusing to replace existing $link" >&2
  exit 2
fi
tmp_parent=${TMPDIR:-"$HOME/.cache/opencode/tmp"}
mkdir -p "$tmp_parent"
tmp=$(mktemp -d "${tmp_parent%/}/delegate-render-test.XXXXXX")
link_owned=0
cleanup() {
  if [ "$link_owned" -eq 1 ] && [ -L "$link" ] &&
    [ "$(readlink "$link")" = "$tmp/node_modules" ]; then
    rm "$link"
  fi
  rm -rf "$tmp"
}
trap cleanup EXIT
cat > "$tmp/package.json" <<'JSON'
{"private":true,"devDependencies":{"@opentui/solid":"0.5.17","solid-js":"1.9.12"}}
JSON
(cd "$tmp" && bun install --no-progress)
ln -s "$tmp/node_modules" "$link"
link_owned=1
bun test dot_config/opencode/herdr-delegates/sidebar-row.test.tsx
```
