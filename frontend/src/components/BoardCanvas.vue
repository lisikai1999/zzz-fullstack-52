<template>
  <svg
    ref="svgRef"
    class="board-canvas"
    :viewBox="`${viewBox.x} ${viewBox.y} ${viewBox.w} ${viewBox.h}`"
    @mousedown="onMouseDown"
    @mousemove="onMouseMove"
    @mouseup="onMouseUp"
    @wheel.prevent="onWheel"
    @contextmenu.prevent
  >
    <!-- Board outline -->
    <rect
      v-if="project"
      x="0" y="0"
      :width="project.board_width_mm"
      :height="project.board_height_mm"
      fill="#1a1a1a"
      stroke="#444"
      stroke-width="0.3"
    />

    <!-- Grid dots -->
    <g v-if="project && showGrid" opacity="0.2">
      <circle
        v-for="dot in gridDots"
        :key="`${dot.x}-${dot.y}`"
        :cx="dot.x" :cy="dot.y" r="0.1"
        fill="#666"
      />
    </g>

    <!-- Traces per layer -->
    <g v-for="layer in visibleLayers" :key="`traces-${layer}`" :opacity="layer === activeLayer ? 1 : 0.3">
      <polyline
        v-for="(trace, ti) in tracesByLayer(layer)"
        :key="`trace-${ti}`"
        :points="tracePoints(trace)"
        fill="none"
        :stroke="getLayerColor(layer)"
        :stroke-width="trace.width_mm"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
    </g>

    <!-- Vias -->
    <g>
      <g v-for="(via, vi) in boardStore.vias" :key="`via-${vi}`">
        <circle :cx="via.x_mm" :cy="via.y_mm" :r="via.diameter_mm / 2" fill="#888" stroke="#fff" stroke-width="0.1" />
        <circle :cx="via.x_mm" :cy="via.y_mm" :r="via.drill_mm / 2" fill="#1a1a1a" />
      </g>
    </g>

    <!-- Components -->
    <g v-for="comp in boardStore.components" :key="comp.id">
      <g
        :transform="`translate(${comp.x_mm}, ${comp.y_mm}) rotate(${comp.rotation_deg})`"
        :class="{ 'dragging': dragTarget?.id === comp.id, 'selected': selectedComponent?.id === comp.id }"
        @mousedown.stop="startDrag($event, comp)"
      >
        <rect
          :x="-comp.width_mm / 2"
          :y="-comp.height_mm / 2"
          :width="comp.width_mm"
          :height="comp.height_mm"
          :fill="comp.layer === 0 ? '#331111' : '#111133'"
          :stroke="selectedComponent?.id === comp.id ? '#ffff00' : (comp.layer === 0 ? '#ff4444' : '#4444ff')"
          stroke-width="0.2"
          rx="0.3"
        />
        <!-- Pins -->
        <circle
          v-for="pin in comp.pins"
          :key="pin.pin_number"
          :cx="pin.x_offset_mm"
          :cy="pin.y_offset_mm"
          r="0.3"
          :fill="comp.layer === 0 ? '#ff6666' : '#6666ff'"
        />
        <!-- Reference label -->
        <text
          x="0" y="0"
          text-anchor="middle"
          dominant-baseline="central"
          :font-size="Math.min(comp.width_mm, comp.height_mm) * 0.35"
          fill="#fff"
          style="pointer-events: none; user-select: none;"
        >{{ comp.reference }}</text>
        <!-- Lock indicator -->
        <text
          v-if="comp.is_locked"
          :x="comp.width_mm / 2 - 0.5"
          :y="-comp.height_mm / 2 + 0.8"
          font-size="1.2"
          fill="#ffa500"
          style="pointer-events: none;"
        >L</text>
      </g>
    </g>

    <!-- Ratsnest (unrouted connections) -->
    <g opacity="0.4">
      <line
        v-for="(rat, ri) in ratsnest"
        :key="`rat-${ri}`"
        :x1="rat.x1" :y1="rat.y1" :x2="rat.x2" :y2="rat.y2"
        stroke="#ffff00"
        stroke-width="0.1"
        stroke-dasharray="0.5,0.5"
      />
    </g>

    <!-- DRC violation markers -->
    <g>
      <g
        v-for="v in drcMarkers"
        :key="`drc-${v.id}`"
        @click.stop="drcStore.selectViolation(v)"
        style="cursor: pointer;"
      >
        <circle
          :cx="v.x_mm" :cy="v.y_mm" r="1.5"
          :fill="v.severity === 'error' ? 'rgba(255,0,0,0.3)' : 'rgba(255,165,0,0.3)'"
          :stroke="v.severity === 'error' ? '#ff0000' : '#ffa500'"
          stroke-width="0.2"
        />
        <text
          :x="v.x_mm" :y="(v.y_mm || 0) + 0.3"
          text-anchor="middle" dominant-baseline="central"
          font-size="1.2" fill="#ff0000"
          style="pointer-events: none;"
        >!</text>
      </g>
    </g>
  </svg>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useProjectStore } from '../stores/project'
import { useBoardStore } from '../stores/board'
import { useDrcStore } from '../stores/drc'
import { useLayerStore } from '../stores/layers'
import { getLayerColor } from '../utils/colors'
import type { Component, Trace, DRCViolation } from '../types'

const projectStore = useProjectStore()
const boardStore = useBoardStore()
const drcStore = useDrcStore()
const layerStore = useLayerStore()

const svgRef = ref<SVGSVGElement | null>(null)
const viewBox = ref({ x: -10, y: -10, w: 120, h: 120 })
const showGrid = ref(true)
const selectedComponent = ref<Component | null>(null)

const activeLayer = computed(() => layerStore.activeLayer)
const visibleLayers = computed(() => layerStore.visibleLayers)

const dragTarget = ref<Component | null>(null)
const isPanning = ref(false)
const lastMouse = ref({ x: 0, y: 0 })

const project = computed(() => projectStore.currentProject)

watch(project, (p) => {
  if (p) {
    viewBox.value = { x: -5, y: -5, w: p.board_width_mm + 10, h: p.board_height_mm + 10 }
  }
})

const gridDots = computed(() => {
  if (!project.value) return []
  const dots: { x: number; y: number }[] = []
  const step = Math.max(project.value.grid_resolution_mm * 10, 2.54)
  for (let x = 0; x <= project.value.board_width_mm; x += step) {
    for (let y = 0; y <= project.value.board_height_mm; y += step) {
      dots.push({ x, y })
    }
  }
  return dots
})

const ratsnest = computed(() => {
  const lines: { x1: number; y1: number; x2: number; y2: number }[] = []
  const routedNets = new Set(boardStore.traces.map(t => t.net_id))

  for (const net of boardStore.nets) {
    if (routedNets.has(net.id)) continue
    if (net.pins.length < 2) continue
    const pinPositions = net.pins.map(p => {
      const comp = boardStore.components.find(c => c.id === p.component_id)
      if (!comp) return null
      const fpPin = comp.pins.find(fp => fp.pin_number === p.pin_number)
      if (!fpPin) return { x: comp.x_mm, y: comp.y_mm }
      return { x: comp.x_mm + fpPin.x_offset_mm, y: comp.y_mm + fpPin.y_offset_mm }
    }).filter(Boolean) as { x: number; y: number }[]

    for (let i = 1; i < pinPositions.length; i++) {
      lines.push({ x1: pinPositions[0].x, y1: pinPositions[0].y, x2: pinPositions[i].x, y2: pinPositions[i].y })
    }
  }
  return lines
})

const drcMarkers = computed(() => {
  return drcStore.violations.filter(v => v.x_mm !== null && v.y_mm !== null)
})

function tracesByLayer(layer: number): Trace[] {
  return boardStore.traces.filter(t => t.layer === layer)
}

function tracePoints(trace: Trace): string {
  if (!trace.segments.length) return ''
  const points: string[] = []
  points.push(`${trace.segments[0].x1_mm},${trace.segments[0].y1_mm}`)
  for (const seg of trace.segments) {
    points.push(`${seg.x2_mm},${seg.y2_mm}`)
  }
  return points.join(' ')
}

function svgCoords(event: MouseEvent): { x: number; y: number } {
  const svg = svgRef.value!
  const rect = svg.getBoundingClientRect()
  const x = viewBox.value.x + (event.clientX - rect.left) / rect.width * viewBox.value.w
  const y = viewBox.value.y + (event.clientY - rect.top) / rect.height * viewBox.value.h
  return { x, y }
}

function startDrag(event: MouseEvent, comp: Component) {
  if (event.button === 0) {
    selectedComponent.value = comp
    if (!comp.is_locked) {
      dragTarget.value = comp
      lastMouse.value = svgCoords(event)
    }
  }
}

function onMouseDown(event: MouseEvent) {
  if (event.button === 1 || (event.button === 0 && event.shiftKey)) {
    isPanning.value = true
    lastMouse.value = { x: event.clientX, y: event.clientY }
  } else if (event.button === 0 && !dragTarget.value) {
    selectedComponent.value = null
  }
}

function onMouseMove(event: MouseEvent) {
  if (isPanning.value) {
    const svg = svgRef.value!
    const rect = svg.getBoundingClientRect()
    const dx = (event.clientX - lastMouse.value.x) / rect.width * viewBox.value.w
    const dy = (event.clientY - lastMouse.value.y) / rect.height * viewBox.value.h
    viewBox.value.x -= dx
    viewBox.value.y -= dy
    lastMouse.value = { x: event.clientX, y: event.clientY }
  } else if (dragTarget.value) {
    const coords = svgCoords(event)
    const comp = dragTarget.value
    const idx = boardStore.components.findIndex(c => c.id === comp.id)
    if (idx >= 0) {
      boardStore.components[idx].x_mm = coords.x
      boardStore.components[idx].y_mm = coords.y
    }
  }
}

function onMouseUp(event: MouseEvent) {
  if (dragTarget.value && projectStore.currentProject) {
    const comp = dragTarget.value
    boardStore.updateComponentProps(projectStore.currentProject.id, comp.id, {
      x_mm: comp.x_mm,
      y_mm: comp.y_mm,
      rotation_deg: comp.rotation_deg,
      is_locked: comp.is_locked,
    })
  }
  dragTarget.value = null
  isPanning.value = false
}

function onWheel(event: WheelEvent) {
  const factor = event.deltaY > 0 ? 1.1 : 0.9
  const coords = svgCoords(event)
  viewBox.value.x = coords.x - (coords.x - viewBox.value.x) * factor
  viewBox.value.y = coords.y - (coords.y - viewBox.value.y) * factor
  viewBox.value.w *= factor
  viewBox.value.h *= factor
}

function onKeyDown(event: KeyboardEvent) {
  if (!selectedComponent.value || !projectStore.currentProject) return
  const comp = selectedComponent.value
  const pid = projectStore.currentProject.id

  if (event.key === 'r' || event.key === 'R') {
    if (comp.is_locked) return
    const newRotation = (comp.rotation_deg + 90) % 360
    const idx = boardStore.components.findIndex(c => c.id === comp.id)
    if (idx >= 0) {
      boardStore.components[idx].rotation_deg = newRotation
    }
    boardStore.updateComponentProps(pid, comp.id, { rotation_deg: newRotation })
  } else if (event.key === 'l' || event.key === 'L') {
    const newLocked = !comp.is_locked
    const idx = boardStore.components.findIndex(c => c.id === comp.id)
    if (idx >= 0) {
      boardStore.components[idx].is_locked = newLocked
    }
    boardStore.updateComponentProps(pid, comp.id, { is_locked: newLocked })
  }
}

onMounted(() => {
  window.addEventListener('keydown', onKeyDown)
})

import { onUnmounted } from 'vue'
onUnmounted(() => {
  window.removeEventListener('keydown', onKeyDown)
})

defineExpose({ showGrid })
</script>

<style scoped>
.board-canvas {
  width: 100%;
  height: 100%;
  background: #0d0d0d;
  cursor: crosshair;
}
.dragging rect { stroke: #00ff00 !important; stroke-width: 0.3; }
.selected rect { stroke: #ffff00 !important; }
</style>
