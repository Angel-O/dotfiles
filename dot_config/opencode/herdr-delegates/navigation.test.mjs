import assert from "node:assert/strict"
import test from "node:test"
import { createSidebarRows, outgoingTargets } from "./navigation.js"
import { registerNavigationCommand } from "./herdr.js"

const agents = [
  { name: "worker", color: "green" },
  { name: "architect", color: "blue" },
]

function target(role, status, name = role) {
  return {
    label: `${role} · ${name}`,
    destinationRole: role,
    record: { delegateRole: role, launchName: name },
    agent: { agent_status: status, name },
  }
}

test("sidebar rows keep the working dot and do not treat missing session data as viewed", () => {
  const targets = [
    target("worker", "working", "one"),
    target("architect", "working", "two"),
    ...["idle", "done", "blocked", "unknown", undefined].map((status) =>
      target("worker", status, String(status))),
  ]
  const rows = createSidebarRows(() => targets, () => agents, "default")()

  assert.deepEqual(rows.map(({ status }) => status), ["●", "●", "✓", "✓", "✓", "✓", "✓"])
  assert.deepEqual(rows.slice(0, 2).map(({ roleTag }) => roleTag), ["[w]", "[a]"])
  assert.ok(rows.every(({ status }) => status.length === 1))
  assert.ok(rows.slice(0, 2).every(({ roleTag }) => roleTag.length === 3))
  assert.deepEqual(rows.slice(0, 2).map(({ name }) => name), ["one", "two"])
  assert.deepEqual(rows.slice(0, 2).map(({ color }) => color), ["green", "blue"])
  assert.deepEqual(rows.slice(0, 2).map(({ label }) => label), ["worker · one", "architect · two"])
})

test("sidebar rows preserve outgoing-target name disambiguation", () => {
  const records = ["sesAAA001", "sesBBB002"].map((delegateSessionID) => ({
    record: {
      schemaVersion: 1,
      orchestratorSessionID: "sesOrchestrator",
      delegateSessionID,
      delegateRole: "worker",
      launchName: "shared",
    },
    filename: `${delegateSessionID}.json`,
  }))
  const agents = records.map(({ record }, index) => ({
    name: "shared",
    pane_id: `pane-${index}`,
    agent_session: {
      agent: "opencode",
      kind: "id",
      source: "herdr:opencode",
      value: record.delegateSessionID,
    },
  }))
  const targets = outgoingTargets(records, "sesOrchestrator", agents)
  const rows = createSidebarRows(() => targets, () => [], "default")()

  assert.equal(new Set(rows.map(({ name }) => name)).size, 2)
  assert.deepEqual(rows.map(({ name }) => name), targets.map(({ label }) => label.slice("worker · ".length)))
})

test("sidebar navigation still focuses the selected linked session", async () => {
  const destination = {
    destinationSessionID: "ses1",
    destinationRole: "worker",
    record: { delegateRole: "worker" },
  }
  const target = { label: "worker · one", target: destination }
  let command
  let focused
  const api = {
    keymap: { layer: (readLayer) => { command = readLayer().commands[0] } },
    ui: { dialog: { select: async ({ options }) => options[0].value } },
  }

  registerNavigationCommand(api, () => [target], (selected) => { focused = selected })
  await command.run()

  assert.equal(command.title, "Navigate linked session")
  assert.equal(focused, target.target)
})
