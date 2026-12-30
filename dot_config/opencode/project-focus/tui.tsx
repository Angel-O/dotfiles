/** @jsxImportSource @opentui/solid */
import { Plugin } from "@opencode/plugin/tui"
import { SyntaxStyle } from "@opentui/core"
import { useTerminalDimensions } from "@opentui/solid"
import { createSignal, onCleanup, Show } from "solid-js"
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

function ProjectFocusViewer(props: { api: any; document: { path: string; text: string }; saved: (text: string) => void }) {
  const [viewport, setViewport] = createSignal<any>(null)
  const terminal = useTerminalDimensions()
  const syntaxStyle = SyntaxStyle.fromStyles(
    {
      default: { fg: props.api.theme.text.base },
      "markup.heading": { fg: props.api.theme.text.base, bold: true },
      "markup.strong": { fg: props.api.theme.text.base, bold: true },
      "markup.italic": { fg: props.api.theme.text.base, italic: true },
      "markup.raw": { fg: props.api.theme.text.base },
      "markup.quote": { fg: props.api.theme.text.base, italic: true },
      "markup.list": { fg: props.api.theme.text.base },
      "markup.link": { fg: props.api.theme.text.base, underline: true },
      "markup.link.label": { fg: props.api.theme.text.base, underline: true },
      "markup.link.url": { fg: props.api.theme.text.base, underline: true },
    },
    props.api.renderer.nativeScene,
  )
  onCleanup(() => {
    void props.api.renderer.idle().then(() => syntaxStyle.destroy())
  })
  props.api.keymap.layer(() => ({
    mode: "modal",
    target: () => viewport(),
    commands: [
      {
        bind: "e",
        run: () => showEditor(props.api, props.document, props.saved),
      },
      { bind: "escape", run: () => props.api.ui.dialog.clear() },
    ],
  }))

  return (
    <box flexDirection="column" gap={1} width="100%" height={Math.max(1, Math.floor(terminal().height * 0.8) - 1)} paddingX={3} paddingY={1}>
      <text selectable={false} flexShrink={0}>{props.document.path}</text>
      <scrollbox
        ref={(value: any) => {
          setViewport(value)
          value.focus()
        }}
        focused
        flexGrow={1}
        flexBasis={0}
        minHeight={0}
        scrollY
      >
        <markdown content={props.document.text} syntaxStyle={syntaxStyle} fg={props.api.theme.text.base} />
      </scrollbox>
      <text selectable={false} flexShrink={0}>e edit · Esc close</text>
    </box>
  )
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
            <Show
              when={document()?.exists}
              fallback={
                <box
                  flexDirection="row"
                  gap={1}
                  onMouseUp={async (event: any) => {
                    if (event.button !== 0) return
                    event.preventDefault()
                    const current = await load()
                    if (current?.path) {
                      showEditor(api, current, (text) => setDocument({ ...current, exists: true, text }))
                    }
                  }}
                >
                  <text selectable={false}>+</text>
                  <text selectable={false}>create</text>
                </box>
              }
            >
              <box flexDirection="row" gap={3}>
                <box
                  flexDirection="row"
                  gap={1}
                  onMouseUp={async (event: any) => {
                    if (event.button !== 0) return
                    event.preventDefault()
                    const current = await load()
                    if (current?.path) {
                      api.ui.dialog.show(() => <ProjectFocusViewer api={api} document={current} saved={(text) => setDocument({ ...current, exists: true, text })} />)
                      api.ui.dialog.set({ size: "xlarge", centered: true })
                    }
                  }}
                >
                  <text selectable={false}>◉</text>
                  <text selectable={false}>view</text>
                </box>
                <box
                  flexDirection="row"
                  gap={1}
                  onMouseUp={async (event: any) => {
                    if (event.button !== 0) return
                    event.preventDefault()
                    const current = await load()
                    if (current?.path) {
                      showEditor(api, current, (text) => setDocument({ ...current, exists: true, text }))
                    }
                  }}
                >
                  <text selectable={false}>✎</text>
                  <text selectable={false}>edit</text>
                </box>
              </box>
            </Show>
          </box>
        </Show>
      ),
    })
    return slot
  },
})
