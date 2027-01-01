import { basename, isAbsolute } from "node:path"

const SUPPORTED_EDITORS = new Set(["hx", "nvim", "vim", "vi", "nano"])

export function selectProjectEditor(env = process.env) {
  const selected = env.VISUAL || env.EDITOR
  if (!selected) return null

  if (isAbsolute(selected)) {
    return SUPPORTED_EDITORS.has(basename(selected)) ? selected : null
  }

  return SUPPORTED_EDITORS.has(selected) ? selected : null
}
