import assert from "node:assert/strict"
import { execFile as execFileCallback } from "node:child_process"
import { chmod, mkdtemp, mkdir, readFile, realpath, rm, writeFile } from "node:fs/promises"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { promisify } from "node:util"
import { after, before, test } from "node:test"
import { readProjectFocus, saveProjectFocus } from "../dot_config/opencode/project-focus/document.js"

const execFile = promisify(execFileCallback)
let root
let primary
let linked

before(async () => {
  root = await mkdtemp(join(tmpdir(), "project-focus-"))
  primary = join(root, "primary")
  linked = join(root, "linked")
  await mkdir(primary)
  await execFile("git", ["init", "-q", primary])
  await writeFile(join(primary, "tracked"), "fixture")
  await execFile("git", ["-C", primary, "add", "tracked"])
  await execFile("git", ["-C", primary, "commit", "-qm", "fixture"], {
    env: { ...process.env, GIT_AUTHOR_NAME: "Test", GIT_AUTHOR_EMAIL: "test@example.invalid", GIT_COMMITTER_NAME: "Test", GIT_COMMITTER_EMAIL: "test@example.invalid" },
  })
  await execFile("git", ["-C", primary, "worktree", "add", "-q", "--detach", linked, "HEAD"])
  primary = await realpath(primary)
  linked = await realpath(linked)
})

after(async () => {
  if (root) await rm(root, { recursive: true, force: true })
})

test("resolves one primary-root document from both worktrees and distinguishes absence from empty", async () => {
  const absent = await readProjectFocus(primary)
  assert.equal(absent.path, join(primary, "project_focus.md"))
  assert.equal(absent.exists, false)
  assert.equal(absent.text, "")
  assert.deepEqual(await readProjectFocus(linked), absent)

  await writeFile(absent.path, "")
  assert.deepEqual(await readProjectFocus(linked), { ...absent, exists: true })
  await writeFile(absent.path, "# fresh on-disk text\n")
  assert.equal((await readProjectFocus(linked)).text, "# fresh on-disk text\n")
})

test("explicit save writes multiline text only to the shared target", async () => {
  const { path } = await readProjectFocus(linked)
  const text = "# Project Focus\n\n- first line\n- second line\n"
  await saveProjectFocus(path, text)
  assert.equal(await readFile(join(primary, "project_focus.md"), "utf8"), text)
  await assert.rejects(readFile(join(linked, "project_focus.md")), { code: "ENOENT" })
})

test("outside Git has no target", async () => {
  const outside = join(root, "outside")
  await mkdir(outside)
  assert.deepEqual(await readProjectFocus(outside), { path: null, exists: false, text: "" })

  const bare = join(root, "bare.git")
  await execFile("git", ["init", "-q", "--bare", bare])
  assert.deepEqual(await readProjectFocus(bare), { path: null, exists: false, text: "" })

  const fakeBin = join(root, "localized-git")
  const fakeGit = join(fakeBin, "git")
  await mkdir(fakeBin)
  await writeFile(fakeGit, "#!/bin/sh\nprintf 'fatal: kein Git-Repository\\n' >&2\nexit 128\n")
  await chmod(fakeGit, 0o755)
  const path = process.env.PATH
  process.env.PATH = `${fakeBin}:${path}`
  try {
    assert.deepEqual(await readProjectFocus(outside), { path: null, exists: false, text: "" })
  } finally {
    process.env.PATH = path
  }
})

test("managed global exclude rule matches the repository-root document", async () => {
  const repository = join(root, "ignore-check")
  const excludes = new URL("../dot_gitignore_global", import.meta.url)
  await mkdir(repository)
  await execFile("git", ["init", "-q", repository])
  const result = await execFile("git", [
    "-C", repository, "-c", `core.excludesFile=${decodeURIComponent(excludes.pathname)}`,
    "check-ignore", "-v", "--no-index", "project_focus.md",
  ])
  assert.match(result.stdout, /\/project_focus\.md/)
})

test("sidebar plugin defines the canonical OpenCode plugin ID", async () => {
  const entry = new URL("../dot_config/opencode/project-focus/tui.tsx", import.meta.url).href
  const { stdout } = await execFile("bun", ["-e", `import plugin from ${JSON.stringify(entry)}; process.stdout.write(plugin.id)`], {
    cwd: new URL("..", import.meta.url),
  })
  assert.equal(stdout, "project-focus.sidebar")
})
