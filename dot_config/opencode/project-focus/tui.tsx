/** @jsxImportSource @opentui/solid */
import { Plugin } from "@opencode/plugin/tui"
import { EmbeddedTerminalRenderable, SyntaxStyle } from "@opentui/core"
import { useTerminalDimensions } from "@opentui/solid"
import { createSignal, onCleanup, Show } from "solid-js"
import { readProjectFocus, saveProjectFocus } from "./document.js"
import { selectProjectEditor } from "./editor.js"

type TerminalOwner = { active: boolean; disposers: Set<() => void> }
const terminalOwners = new WeakMap<object, TerminalOwner>()

function ProjectFocusEditor(props: { api: any; document: { path: string; exists: boolean; text: string }; saved: (document: any) => void }) {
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
              props.saved({ ...props.document, exists: true, text })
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

function showBasicEditor(api: any, document: { path: string; exists: boolean; text: string }, refreshed: (document: any) => void) {
  api.ui.dialog.show(() => <ProjectFocusEditor api={api} document={document} saved={refreshed} />)
  api.ui.dialog.set({ size: "xlarge", centered: true })
}

function showEditor(api: any, document: { path: string; exists: boolean; text: string }, refreshed: (document: any) => void) {
  const command = selectProjectEditor()
  if (!command) {
    showBasicEditor(api, document, refreshed)
    return
  }

  const reload = async () => {
    const current = await readProjectFocus(api.location?.directory ?? "")
    refreshed(current)
    return current
  }
  const startupFallback = async () => {
    try {
      const current = await reload()
      if (current.path) showBasicEditor(api, current, refreshed)
      else {
        api.ui.dialog.clear()
        api.ui.toast.show({ message: "Could not load Project Focus", variant: "error" })
      }
    } catch {
      api.ui.dialog.clear()
      api.ui.toast.show({ message: "Could not load Project Focus", variant: "error" })
    }
  }
  api.ui.dialog.show(() => (
    <ProjectFocusTerminal
      api={api}
      path={document.path}
      command={command}
      owner={terminalOwners.get(api)}
      onExit={reload}
      onStartFailure={startupFallback}
    />
  ))
  api.ui.dialog.set({ size: "xlarge", centered: true })
}

function ProjectFocusTerminal(props: { api: any; path: string; command: string; owner?: TerminalOwner; onExit: () => Promise<any>; onStartFailure: () => Promise<void> }) {
  const terminal = useTerminalDimensions()
  let container: any
  let embedded: any
  let child: any
  let disposed = false

  const remove = () => {
    if (disposed) return
    disposed = true
    props.owner?.disposers.delete(remove)
    const keyInput = props.api.renderer.keyInput
    keyInput.off("keypress", onKeypress)
    keyInput.off("paste", onPaste)
    keyInput.off("keyrelease", onKeyrelease)

    const process = child
    child = undefined
    try {
      process?.terminal.close()
    } catch {}
    try {
      process?.kill()
    } catch {}

    const terminalView = embedded
    embedded = undefined
    if (!terminalView) return
    try {
      if (container && terminalView.parent === container) container.remove(terminalView)
    } catch {}
    try {
      // destroy() blurs the renderable and releases its native keyrelease forwarder.
      terminalView.destroy()
    } catch {}
  }

  const ownsInput = () => !disposed && Boolean(embedded?.focused)

  const onKeypress = (event: any) => {
    if (!ownsInput()) return
    embedded.handleKeyPress(event)
    event.preventDefault()
    event.stopPropagation()
  }
  const onPaste = (event: any) => {
    if (!ownsInput()) return
    embedded.handlePaste(event)
    event.preventDefault()
    event.stopPropagation()
  }
  const onKeyrelease = (event: any) => {
    if (!ownsInput()) return
    // The prepended global listener runs before EmbeddedTerminalRenderable's internal release listener.
    embedded.handleKeyPress(event)
    event.preventDefault()
    event.stopPropagation()
  }

  const mount = (value: any) => {
    if (!value || embedded || disposed) return
    container = value
    try {
      embedded = new EmbeddedTerminalRenderable(props.api.renderer, {
        id: "project-focus-embedded-editor",
        width: "100%",
        height: "100%",
        flexGrow: 1,
        flexBasis: 0,
        minHeight: 0,
        cols: 1,
        rows: 1,
        onData: (data: Uint8Array) => child?.terminal.write(data),
        onTerminalResize: (cols: number, nextRows: number) => child?.terminal.resize(cols, nextRows),
      })
      container.add(embedded)
      embedded.focus()
      const keyInput = props.api.renderer.keyInput
      const addFirst = keyInput.prependListener?.bind(keyInput) ?? keyInput.on.bind(keyInput)
      addFirst("keypress", onKeypress)
      addFirst("paste", onPaste)
      addFirst("keyrelease", onKeyrelease)
      if (props.owner) {
        if (!props.owner.active) {
          remove()
          return
        }
        props.owner.disposers.add(remove)
      }

      void (async () => {
        try {
          await new Promise<void>((resolve) => props.api.renderer.requestAnimationFrame(() => resolve()))
          await new Promise<void>((resolve) => props.api.renderer.requestAnimationFrame(() => resolve()))
          if (disposed || !embedded) return
          const layout = embedded.getComputedLayout()
          const columns = Math.max(1, Math.floor(layout.width))
          const rows = Math.max(1, Math.floor(layout.height))
          if (!layout.width || !layout.height) throw new Error("Embedded terminal has no measured viewport")
          const editorProcess = Bun.spawn([props.command, props.path], {
            terminal: {
              cols: columns,
              rows,
              data: (_pty: any, data: Uint8Array) => embedded?.write(data),
            },
          })
          child = editorProcess
          void editorProcess.exited.then(async () => {
            if (disposed) return
            try {
              await props.onExit()
            } catch {
              props.api.ui.toast.show({ message: "Could not reload Project Focus", variant: "error" })
            }
            if (!disposed) props.api.ui.dialog.clear()
          })
        } catch {
          remove()
          void props.onStartFailure()
        }
      })()
    } catch (error) {
      remove()
      void props.onStartFailure()
    }
  }

  props.api.keymap.layer(() => ({
    mode: "modal",
    target: () => embedded,
    commands: [
      { bind: "escape", run: () => {} },
      { bind: "ctrl+c", run: () => {} },
    ],
  }))
  onCleanup(remove)
  return (
    <box flexDirection="column" gap={1} width="100%" height={Math.max(1, Math.floor(terminal().height * 0.8) - 1)} paddingX={3} paddingY={1}>
      <text selectable={false} flexShrink={0}>{props.path}</text>
      <box ref={mount} flexGrow={1} flexBasis={0} minHeight={0} />
    </box>
  )
}

function ProjectFocusViewer(props: { api: any; document: { path: string; exists: boolean; text: string }; saved: (document: any) => void }) {
  const [viewport, setViewport] = createSignal<any>(null)
  const terminal = useTerminalDimensions()
  const theme = props.api.theme
  const markdown = theme.markdown
  const syntaxStyle = SyntaxStyle.fromStyles(
    {
      default: { fg: markdown.text },
      "markup.heading": { fg: markdown.heading, bold: true },
      "markup.heading.1": { fg: markdown.heading, bold: true, underline: true },
      "markup.heading.2": { fg: markdown.heading, bold: true },
      "markup.heading.3": { fg: markdown.heading, bold: true },
      "markup.heading.4": { fg: markdown.heading, bold: true },
      "markup.heading.5": { fg: markdown.heading, bold: true },
      "markup.heading.6": { fg: markdown.heading, bold: true },
      "markup.strong": { fg: markdown.strong, bold: true },
      "markup.italic": { fg: markdown.emphasis, italic: true },
      "markup.raw": { fg: markdown.code, bg: theme.background.raised.high },
      "markup.quote": { fg: markdown.blockQuote },
      "markup.list": { fg: markdown.listItem },
      "markup.link": { fg: markdown.link, underline: true },
      "markup.link.label": { fg: markdown.linkText, underline: true },
      "markup.link.url": { fg: markdown.link, underline: true },
      conceal: { fg: markdown.horizontalRule },
      comment: { fg: theme.syntax.comment },
      keyword: { fg: theme.syntax.keyword },
      function: { fg: theme.syntax.function },
      variable: { fg: theme.syntax.variable },
      string: { fg: theme.syntax.string },
      number: { fg: theme.syntax.number },
      type: { fg: theme.syntax.type },
      operator: { fg: theme.syntax.operator },
      punctuation: { fg: theme.syntax.punctuation },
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
        <markdown content={props.document.text} syntaxStyle={syntaxStyle} />
      </scrollbox>
      <text selectable={false} flexShrink={0}>e edit · Esc close</text>
    </box>
  )
}

export default Plugin.define({
  id: "project-focus.sidebar",
  setup(api: any) {
    const owner: TerminalOwner = { active: true, disposers: new Set() }
    terminalOwners.set(api, owner)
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
                      showEditor(api, current, setDocument)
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
                      api.ui.dialog.show(() => <ProjectFocusViewer api={api} document={current} saved={setDocument} />)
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
                      showEditor(api, current, setDocument)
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
    return () => {
      if (!owner.active) return
      owner.active = false
      for (const dispose of [...owner.disposers]) {
        try {
          dispose()
        } catch {}
      }
      owner.disposers.clear()
      slot()
      if (terminalOwners.get(api) === owner) terminalOwners.delete(api)
    }
  },
})
