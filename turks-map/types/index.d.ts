export type MapView = {
  mode: 'chat' | 'all'
  yaw: number
  pitch: number
  zoom: number
  sel: string
  query: string
  open: string[]
  rev: number
}

declare module 'claude-code' {
  interface PluginState {
    'turks-map': { view: Shaped<MapView> }
  }
}
