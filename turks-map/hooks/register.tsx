// @ts-nocheck -- plain data from the map script; strict index typing adds noise
import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'
import type { MapView } from '../types'

// Turks Map: a "◆ MAP" bar above the message box (desktop app and CLI).
// Full screen opens the interactive map (map/claude_map.py --app) as a full-screen
// browser app window over Claude Code; Esc or ✕ closes it. No model calls.

const START: MapView = { mode: 'chat', yaw: 0, pitch: 0, zoom: 1, sel: '', query: '', open: [], rev: 0 }
const view = atom({ plugin: 'turks-map', key: 'view' } as const, START, { shape: 'view-1' })

const stats: Record<string, string> = {}
let python = ''

async function arg($, mode) { return mode === 'all' ? 'all' : await $.session.id() }

// Runs the map script with the first Python found (python, python3, py).
async function runMap($, args: string[]) {
  const script = `${$.plugin.root}/map/claude_map.py`
  const tries = python ? [python] : ['python', 'python3', 'py']
  let last = { exitCode: 1, stdout: '', stderr: 'Python not found: install Python 3 and add it to PATH.' }
  for (const exe of tries) {
    try {
      const out = await $.process.run([exe, script, ...args])
      if (out.exitCode === 0) { python = exe; return out }
      last = out
      if (python) break
    } catch (err) { /* this name is not on PATH: try the next */ }
  }
  return last
}

async function statLine($, mode): Promise<string> {
  if (stats[mode]) return stats[mode]
  const out = await runMap($, [await arg($, mode), '--json'])
  if (out.exitCode !== 0) return String(out.stderr || 'map script failed').split('\n').filter(Boolean).pop()
  try {
    const d = JSON.parse(out.stdout)
    return (stats[mode] = d.stats.slice(0, 5).map(s => `${s[0]} ${s[1]}`).join(' · '))
  } catch { return 'map data unreadable' }
}

async function openFull($, mode) {
  delete stats[mode]
  const out = await runMap($, [await arg($, mode), '--app'])
  if (out.exitCode !== 0) await $.ui.toast('Map failed to open: ' + String(out.stderr || '').slice(0, 200))
  return out
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'map', description: 'Open the full-screen map ("all" for every chat)', argumentHint: '[all]' })
    return next(e)
  })

  on('command.run', { command: 'map' }, async ($, e) => {
    const a = String(e.args ?? '').trim().toLowerCase()
    const v = await read($, view)
    const mode = a.includes('all') ? 'all' : a.includes('chat') ? 'chat' : v.mode
    const out = await openFull($, mode)
    return { text: out.exitCode === 0 ? 'Map opened full screen. Esc or ✕ closes it.' : 'Map failed to open: ' + String(out.stderr || '').slice(0, 300) }
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (e.props?.hasSurvey) return next(e)
    const { Box, Text, Button } = $.ui.resolve(e)
    const v = await read($, view)
    const line = await statLine($, v.mode)
    const set = mode => update($, view, o => ({ ...o, mode }))
    return (
      <Box flexDirection="row" flexWrap="wrap" gap={1} alignItems="center">
        <Text bold color="#a78bfa">◆ MAP</Text>
        <Text dimColor>{line}</Text>
        <Button key="band-full" hotkey="f" onPress={() => openFull($, v.mode)}>⛶ Full screen</Button>
        <Button key="band-chat" hotkey="c" dimColor={v.mode !== 'chat'} onPress={() => set('chat')}>This chat</Button>
        <Button key="band-all" hotkey="a" dimColor={v.mode !== 'all'} onPress={() => set('all')}>All chats</Button>
      </Box>
    )
  })
}
