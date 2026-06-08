import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from '../api/index'
import type { Component, Net, Trace, ViaInfo } from '../types'

export const useBoardStore = defineStore('board', () => {
  const components = ref<Component[]>([])
  const nets = ref<Net[]>([])
  const traces = ref<Trace[]>([])
  const vias = ref<ViaInfo[]>([])
  const loading = ref(false)
  const routingStats = ref<Record<string, any>>({})

  async function fetchComponents(projectId: number) {
    const res = await api.get(`/projects/${projectId}/components`)
    components.value = res.data
  }

  async function fetchNets(projectId: number) {
    const res = await api.get(`/projects/${projectId}/nets`)
    nets.value = res.data
  }

  async function fetchTraces(projectId: number) {
    const res = await api.get(`/projects/${projectId}/routing/traces`)
    traces.value = res.data
  }

  async function updateComponentPosition(projectId: number, componentId: number, x: number, y: number) {
    const res = await api.put(`/projects/${projectId}/components/${componentId}`, { x_mm: x, y_mm: y })
    const idx = components.value.findIndex(c => c.id === componentId)
    if (idx >= 0) components.value[idx] = res.data
  }

  async function updateComponentProps(projectId: number, componentId: number, props: Record<string, any>) {
    const res = await api.put(`/projects/${projectId}/components/${componentId}`, props)
    const idx = components.value.findIndex(c => c.id === componentId)
    if (idx >= 0) components.value[idx] = res.data
  }

  async function runAutoPlacement(projectId: number, params: any = {}) {
    loading.value = true
    try {
      const res = await api.post(`/projects/${projectId}/placement/auto`, params)
      for (const placed of res.data.components) {
        const idx = components.value.findIndex(c => c.id === placed.id)
        if (idx >= 0) {
          components.value[idx].x_mm = placed.x_mm
          components.value[idx].y_mm = placed.y_mm
        }
      }
      return res.data.metrics
    } finally {
      loading.value = false
    }
  }

  async function runAutoRouting(projectId: number, params: any = {}) {
    loading.value = true
    try {
      const res = await api.post(`/projects/${projectId}/routing/auto`, params)
      traces.value = res.data.traces
      vias.value = res.data.vias
      routingStats.value = res.data.stats
      return res.data.stats
    } finally {
      loading.value = false
    }
  }

  async function clearRouting(projectId: number) {
    await api.delete(`/projects/${projectId}/routing/clear`)
    traces.value = []
    vias.value = []
    routingStats.value = {}
  }

  async function importNetlist(projectId: number, netlist: any) {
    const res = await api.post(`/projects/${projectId}/nets/import`, netlist)
    nets.value = res.data
    await fetchComponents(projectId)
  }

  return {
    components, nets, traces, vias, loading, routingStats,
    fetchComponents, fetchNets, fetchTraces,
    updateComponentPosition, updateComponentProps, runAutoPlacement, runAutoRouting, clearRouting, importNetlist,
  }
})
