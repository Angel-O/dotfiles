/** @jsxImportSource @opentui/solid */
import { Plugin } from "@opencode/plugin/tui"
import { useTerminalDimensions } from "@opentui/solid"
import { createSignal, Show } from "solid-js"
import { readProjectFocus, saveProjectFocus } from "./document.js"

function ProjectFocusEditor(props: { api: any; document: { path: string; text: string }; saved: (text: string) => void }) {
  const [editor, setEditor] = createSignal<any>(null)
  const terminal = useTerminalDimensions()
  props.api.keymap.layer(() => {
    const target = editor()
    return {
      mode: "modal",
      target: () => target,
      commands: [
        {
          bind: "ctrl+s",
          run: async () => {
            const text = editor()?.plainText
            if (text === undefined) return
            try {
              await saveProjectFocus(props.document.path, text)
              props.saved(text)
              props.api.ui.dialog.clear()
            } catch {
              props.api.ui.toast.show({ message: "Could not save Project Focus", variant: "error" })
            }
          },
        },
        { bind: "escape", run: () => props.api.ui.dialog.clear() },
      ],
    }
  })

  return (
    <box flexDirection="column" gap={1} width="100%" height={Math.max(1, Math.floor(terminal().height * 0.8) - 1)} paddingX={3} paddingY={1}>
      <text selectable={false} flexShrink={0}>{props.document.path}</text>
      <textarea
        ref={(value: any) => {
          setEditor(value)
          value.focus()
        }}
        initialValue={props.document.text}
        flexGrow={1}
        flexBasis={0}
        minHeight={0}
      />
      <text selectable={false} flexShrink={0}>Ctrl+S saves · Esc closes without saving</text>
    </box>
  )
}

function showEditor(api: any, document: { path: string; text: string }, saved: (text: string) => void) {
  api.ui.dialog.show(() => <ProjectFocusEditor api={api} document={document} saved={saved} />)
  api.ui.dialog.set({ size: "xlarge", centered: true })
}

export default Plugin.define({
  id: "project-focus.sidebar",
  setup(api: any) {
    const [document, setDocument] = createSignal<any>(null)
    const load = async () => {
      try {
        const current = await readProjectFocus(api.location?.directory ?? "")
        setDocument(current)
        return current
      } catch {
        api.ui.toast.show({ message: "Could not load Project Focus", variant: "error" })
        return null
      }
    }

    void load()
    const slot = api.ui.slot({
      append: "sidebar.content",
      render: () => (
        <Show when={document()?.path}>
          <box flexDirection="column">
            <text fg={api.theme.text.base} selectable={false}>
              <strong>Project Focus</strong>
            </text>
            <box
              flexDirection="row"
              gap={1}
              onMouseUp={async (event: any) => {
                if (event.button !== 0) return
                event.preventDefault()
                const current = await load()
                if (current?.path) {
                  showEditor(api, current, (text) => {
                    setDocument({ ...current, exists: true, text })
                  })
                }
              }}
            >
              <text selectable={false}>{document()?.exists ? "↗" : "+"}</text>
              <text selectable={false}>{document()?.exists ? "open" : "create"}</text>
            </box>
          </box>
        </Show>
      ),
    })
    return slot
  },
})
