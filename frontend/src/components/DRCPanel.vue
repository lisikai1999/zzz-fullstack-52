<template>
  <div class="drc-panel">
    <h3>DRC Violations ({{ drcStore.violations.length }})</h3>
    <div v-if="drcStore.summary.total !== undefined" class="drc-summary">
      <span class="error-count">{{ drcStore.summary.errors }} errors</span>
      <span class="warning-count">{{ drcStore.summary.warnings }} warnings</span>
    </div>
    <div v-if="drcStore.violations.length === 0" class="empty-state">
      No violations. Run DRC to check.
    </div>
    <div v-else class="violation-list">
      <div
        v-for="v in drcStore.violations"
        :key="v.id"
        class="violation-item"
        :class="{ selected: drcStore.selectedViolation?.id === v.id, error: v.severity === 'error', warning: v.severity === 'warning' }"
        @click="drcStore.selectViolation(v)"
      >
        <span class="violation-icon">{{ v.severity === 'error' ? '✕' : '⚠' }}</span>
        <div class="violation-content">
          <div class="violation-type">{{ v.violation_type.toUpperCase() }}</div>
          <div class="violation-msg">{{ v.message }}</div>
          <div v-if="v.x_mm !== null" class="violation-loc">({{ v.x_mm?.toFixed(2) }}, {{ v.y_mm?.toFixed(2) }})</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useDrcStore } from '../stores/drc'
const drcStore = useDrcStore()
</script>

<style scoped>
.drc-panel { padding: 12px; flex: 1; overflow-y: auto; border-top: 1px solid #333; }
h3 { font-size: 13px; margin-bottom: 8px; color: #aaa; text-transform: uppercase; letter-spacing: 0.5px; }
.drc-summary { display: flex; gap: 12px; margin-bottom: 8px; font-size: 12px; }
.error-count { color: #ff4444; }
.warning-count { color: #ffa500; }
.empty-state { color: #666; font-style: italic; font-size: 12px; }
.violation-list { display: flex; flex-direction: column; gap: 4px; }
.violation-item {
  display: flex; gap: 8px; padding: 6px 8px; border-radius: 4px;
  cursor: pointer; border: 1px solid transparent; font-size: 11px;
}
.violation-item:hover { background: #2a2a4e; }
.violation-item.selected { border-color: #1a73e8; background: #1a2a4e; }
.violation-item.error .violation-icon { color: #ff4444; }
.violation-item.warning .violation-icon { color: #ffa500; }
.violation-icon { font-size: 14px; flex-shrink: 0; }
.violation-type { font-weight: bold; color: #ccc; margin-bottom: 2px; }
.violation-msg { color: #999; }
.violation-loc { color: #666; font-size: 10px; margin-top: 2px; }
</style>
