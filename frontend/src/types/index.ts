export interface Project {
  id: number
  name: string
  description: string
  board_width_mm: number
  board_height_mm: number
  num_layers: number
  grid_resolution_mm: number
  design_rules: DesignRules | null
}

export interface DesignRules {
  min_trace_width_mm: number
  min_trace_spacing_mm: number
  min_via_diameter_mm: number
  min_via_drill_mm: number
  min_pad_spacing_mm: number
  min_component_spacing_mm: number
}

export interface Pin {
  pin_number: number
  name: string
  x_offset_mm: number
  y_offset_mm: number
}

export interface Component {
  id: number
  reference: string
  footprint_name: string
  footprint_id: number
  width_mm: number
  height_mm: number
  x_mm: number
  y_mm: number
  rotation_deg: number
  layer: number
  is_locked: boolean
  pins: Pin[]
}

export interface NetPin {
  id: number
  component_id: number
  component_ref: string
  pin_number: number
}

export interface Net {
  id: number
  name: string
  pins: NetPin[]
}

export interface TraceSegment {
  segment_order: number
  x1_mm: number
  y1_mm: number
  x2_mm: number
  y2_mm: number
}

export interface ViaInfo {
  x_mm: number
  y_mm: number
  diameter_mm: number
  drill_mm: number
  from_layer: number
  to_layer: number
}

export interface Trace {
  id: number
  net_id: number
  net_name: string
  layer: number
  width_mm: number
  segments: TraceSegment[]
  vias: ViaInfo[]
}

export interface DRCViolation {
  id: number
  violation_type: string
  severity: string
  message: string
  x_mm: number | null
  y_mm: number | null
  entity1_type: string | null
  entity1_id: number | null
  entity2_type: string | null
  entity2_id: number | null
}

export interface Footprint {
  id: number
  name: string
  width_mm: number
  height_mm: number
  pin_count: number
  pins: Pin[]
}
