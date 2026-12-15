/** @jsxImportSource @opentui/solid */
import assert from "node:assert/strict"
import test from "node:test"
import { testRender } from "@opentui/solid"
import { SidebarRow } from "./sidebar-row.js"

test("linked rows render compact tags, status, role colors, and navigate on click", async () => {
  const targets = [
    { destinationSessionID: "sesWorker" },
    { destinationSessionID: "sesArchitect" },
    { destinationSessionID: "sesOrchestrator" },
  ]
  const workingRow = { target: targets[0], color: "green", status: "●", roleTag: "[W]", name: "same · sesW1" }
  const idleRow = { target: targets[1], color: "blue", status: " ", roleTag: "[A]", name: "same · sesA2" }
  const incomingRow = { target: targets[2], color: "yellow", label: "orchestrator · main" }
  const navigated: any[] = []
  const { captureCharFrame, captureSpans, mockMouse, renderer } = await testRender(
    () => (
      <box flexDirection="column">
        <SidebarRow row={workingRow}
          onNavigate={(target) => navigated.push(target)} />
        <SidebarRow row={idleRow}
          onNavigate={(target) => navigated.push(target)} />
        <SidebarRow row={incomingRow}
          onNavigate={(target) => navigated.push(target)} />
      </box>
    ),
    { width: 30, height: 4 },
  )
  try {
    await renderer.idle()
    const frame = captureCharFrame()
    assert.match(frame, /● \[W\] same · sesW1/)
    assert.match(frame, /  \[A\] same · sesA2/)
    assert.match(frame, /orchestrator · main/)
    const spans = captureSpans().lines.flatMap(({ spans }) => spans)
    assert.ok(spans.some(({ text, fg }) => text.includes("[W]") && fg.g > fg.r))
    assert.ok(spans.some(({ text, fg }) => text.includes("[A]") && fg.b > fg.r))

    await mockMouse.click(2, 0)
    await mockMouse.click(2, 1)
    await mockMouse.click(2, 2)
    assert.deepEqual(navigated, targets)
  } finally {
    renderer.destroy()
  }
})
