export const LAYER_COLORS: Record<number, string> = {
  0: '#FF0000',
  1: '#0000FF',
  2: '#00CC00',
  3: '#CCCC00',
  4: '#FF00FF',
  5: '#00CCCC',
}

export function getLayerColor(layer: number): string {
  return LAYER_COLORS[layer] || '#888888'
}

export const LAYER_NAMES: Record<number, string> = {
  0: 'Top (F.Cu)',
  1: 'Bottom (B.Cu)',
  2: 'Inner 1',
  3: 'Inner 2',
  4: 'Inner 3',
  5: 'Inner 4',
}
