/** @jsxImportSource @opentui/solid */
export function SidebarRow({ row, onNavigate }: { row: any; onNavigate: (target: any) => void }) {
  return (
    <box
      flexDirection="row"
      gap={1}
      onMouseUp={(event: any) => {
        if (event.button === 0) {
          event.preventDefault()
          onNavigate(row.target)
        }
      }}
    >
      {row.roleTag
        ? (
          <>
            <text fg={row.color} selectable={false}>{row.status}</text>
            <text fg={row.color} selectable={false}>{row.roleTag}</text>
            <text fg={row.color} selectable={false}>{row.name}</text>
          </>
        )
        : <text fg={row.color} selectable={false}>{row.label}</text>}
    </box>
  )
}
