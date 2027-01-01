import test from "node:test"
import assert from "node:assert/strict"
import { selectProjectEditor } from "../dot_config/opencode/project-focus/editor.js"

test("selects first nonempty VISUAL, otherwise EDITOR", () => {
  assert.equal(selectProjectEditor({ VISUAL: "hx", EDITOR: "vim" }), "hx")
  assert.equal(selectProjectEditor({ VISUAL: "", EDITOR: "vim" }), "vim")
  assert.equal(selectProjectEditor({ EDITOR: "nano" }), "nano")
  assert.equal(selectProjectEditor({}), null)
})

test("an unsupported VISUAL is selected but rejected without retrying EDITOR", () => {
  assert.equal(selectProjectEditor({ VISUAL: "code", EDITOR: "hx" }), null)
  assert.equal(selectProjectEditor({ VISUAL: "hx --version", EDITOR: "vim" }), null)
})

test("accepts only the five allowed bare names or absolute executable paths", () => {
  for (const name of ["hx", "nvim", "vim", "vi", "nano"]) {
    assert.equal(selectProjectEditor({ VISUAL: name }), name)
    assert.equal(selectProjectEditor({ VISUAL: `/usr/local/bin/${name}` }), `/usr/local/bin/${name}`)
  }
  for (const value of ["./hx", "hx -x", "bash -c hx", "code", "/usr/bin/code", "/usr/bin/hx --version"]) {
    assert.equal(selectProjectEditor({ VISUAL: value, EDITOR: "vim" }), null, value)
  }
})
