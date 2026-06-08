<template>
  <div class="status-bar">
    <span v-if="boardStore.loading" class="status-item processing">Processing...</span>
    <span v-if="drcStore.loading" class="status-item processing">Running DRC...</span>
    <span class="status-item" v-if="project">
      Board: {{ project.board_width_mm }}mm x {{ project.board_height_mm }}mm | {{ project.num_layers }} layers
    </span>
    <span class="status-item" v-if="boardStore.routingStats.completion_pct !== undefined">
      Routing: {{ boardStore.routingStats.completion_pct }}% | Vias: {{ boardStore.routingStats.total_vias }}
    </span>
    <span class="status-item" v-if="drcStore.violations.length > 0">
      DRC: {{ drcStore.violations.length }} violations
    </span>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useProjectStore } from '../stores/project'
import { useBoardStore } from '../stores/board'
import { useDrcStore } from '../stores/drc'

const projectStore = useProjectStore()
const boardStore = useBoardStore()
const drcStore = useDrcStore()
const project = computed(() => projectStore.currentProject)
</script>

<style scoped>
.status-bar {
  display: flex; gap: 16px; padding: 4px 16px;
  background: #0a0a1a; border-top: 1px solid #333; font-size: 11px; color: #888;
}
.status-item.processing { color: #f9a825; }
</style>
