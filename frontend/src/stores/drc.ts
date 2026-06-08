import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from '../api/index'
import type { DRCViolation } from '../types'

export const useDrcStore = defineStore('drc', () => {
  const violations = ref<DRCViolation[]>([])
  const summary = ref<Record<string, any>>({})
  const selectedViolation = ref<DRCViolation | null>(null)
  const loading = ref(false)

  async function runDrc(projectId: number) {
    loading.value = true
    try {
      const res = await api.post(`/projects/${projectId}/drc/run`)
      violations.value = res.data.violations
      summary.value = res.data.summary
      return res.data.summary
    } finally {
      loading.value = false
    }
  }

  async function fetchViolations(projectId: number) {
    const res = await api.get(`/projects/${projectId}/drc/violations`)
    violations.value = res.data
  }

  function selectViolation(v: DRCViolation | null) {
    selectedViolation.value = v
  }

  async function clearViolations(projectId: number) {
    await api.delete(`/projects/${projectId}/drc/violations`)
    violations.value = []
    summary.value = {}
  }

  return { violations, summary, selectedViolation, loading, runDrc, fetchViolations, selectViolation, clearViolations }
})
