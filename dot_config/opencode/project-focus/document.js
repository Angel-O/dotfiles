import { execFile as execFileCallback } from "node:child_process"
import { readFile, writeFile } from "node:fs/promises"
import { promisify } from "node:util"
import { join } from "node:path"

const execFile = promisify(execFileCallback)
const DOCUMENT_NAME = "project_focus.md"

export async function resolveProjectFocus(location) {
  let inside
  try {
    ({ stdout: inside } = await execFile("git", ["-C", location, "rev-parse", "--is-inside-work-tree"]))
  } catch (error) {
    if (error.code === 128) return null
    throw error
  }
  if (inside.trim() !== "true") return null
  const { stdout } = await execFile("git", ["-C", location, "worktree", "list", "--porcelain"])
  const primary = stdout.match(/^worktree (.+)$/m)?.[1]
  return primary ? join(primary, DOCUMENT_NAME) : null
}

export async function readProjectFocus(location) {
  const path = await resolveProjectFocus(location)
  if (!path) return { path: null, exists: false, text: "" }
  try {
    return { path, exists: true, text: await readFile(path, "utf8") }
  } catch (error) {
    if (error.code === "ENOENT") return { path, exists: false, text: "" }
    throw error
  }
}

export function saveProjectFocus(path, text) {
  return writeFile(path, text, "utf8")
}
