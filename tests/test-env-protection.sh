#!/usr/bin/env bash
set -euo pipefail

source_dir=${SOURCE_DIR:-$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)}

node --input-type=module - "$source_dir/dot_config/opencode/plugins/env-protection.js" <<'JS'
import assert from "node:assert/strict"
import { pathToFileURL } from "node:url"

const { default: plugin } = await import(pathToFileURL(process.argv[2]))
let hookName
let hook
let disposed = 0
const dispose = await plugin.setup({
  tool: {
    hook: async (name, callback) => {
      hookName = name
      hook = callback
      return { dispose: () => { disposed += 1 } }
    },
  },
})
assert.equal(hookName, "execute.before")
assert.equal(typeof hook, "function")
let rejected = false
try {
  await hook({ tool: "read", input: { filePath: "/tmp/project.env" } })
} catch {
  rejected = true
}
assert.equal(rejected, true)
await hook({ tool: "read", input: { filePath: "/tmp/project.txt" } })
await hook({ tool: "write", input: { filePath: "/tmp/project.env" } })
assert.equal(disposed, 0)
dispose()
assert.equal(disposed, 1)
JS
