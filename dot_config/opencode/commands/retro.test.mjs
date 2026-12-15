import assert from "node:assert/strict"
import { readFile } from "node:fs/promises"
import test from "node:test"

const command = await readFile(new URL("./retro.md.tmpl", import.meta.url), "utf8")

test("retro exposes bounded modes and a session default", () => {
  assert.match(command, /description: .*session \| delegate \| subagent/)
  assert.match(command, /`\/retro` or `\/retro session`[\s\S]*Current session only \(default\)/)
  assert.match(command, /Reject any other argument clearly/)
})

test("agent selection is explicit, multi-select, and limited to current-session relationships", () => {
  assert.match(command, /one `question` with `multiple: true`/)
  assert.match(command, /including `All`/)
  assert.match(command, /encoded `HERDR_SOCKET_PATH`/)
  assert.match(command, /whose orchestrator session ID is the current session/)
  assert.match(command, /filtered by `parentID` equal to the current session ID/)
  assert.match(command, /Do not list or inspect unrelated sessions/)
})

test("report is evidence-based, reports limitations, and never acts", () => {
  assert.match(command, /accessible session history\/tool results/)
  assert.match(command, /absent, inaccessible, or has incomplete relationship\/evidence records/)
  assert.match(command, /do not fill gaps by guessing/)
  assert.match(command, /Recommendations are advisory only: do not implement/)
})
