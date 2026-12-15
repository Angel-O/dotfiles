import assert from "node:assert/strict"
import { readFile } from "node:fs/promises"
import test from "node:test"

const command = await readFile(new URL("../dot_config/opencode/commands/retro.md.tmpl", import.meta.url), "utf8")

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
  assert.match(command, /only evidence available in those target sessions/)
  assert.match(command, /absent\/inaccessible\/incomplete-evidence limitations/)
  assert.match(command, /no gap-filling or wider search/)
  assert.match(command, /Recommendations are advisory only:/)
  assert.match(command, /neither caller nor investigator may implement/)
})

test("investigation uses a separate subagent with the original target scope", () => {
  assert.match(command, /separate `investigator` subagent/)
  assert.match(command, /exact original invoking session ID/)
  assert.match(command, /exact target session IDs with their scope\/role/)
  assert.match(command, /only the user-selected eligible agents/)
  assert.match(command, /not the investigator's own session or this new subagent session/)
  assert.match(command, /return findings to the caller/)
  assert.match(command, /investigator agent is unavailable/)
})
