<template>
  <div class="toolbar">
    <div class="toolbar-group">
      <select v-model="selectedProjectId" @change="onProjectChange" class="project-select">
        <option :value="0" disabled>Select Project</option>
        <option v-for="p in projectStore.projects" :key="p.id" :value="p.id">{{ p.name }}</option>
      </select>
      <button @click="showCreateDialog = true" class="btn btn-sm">+ New</button>
    </div>
    <div class="toolbar-group">
      <button @click="onImportNetlist" class="btn" :disabled="!projectStore.currentProject">Import Netlist</button>
      <button @click="onAutoPlace" class="btn btn-primary" :disabled="!projectStore.currentProject || boardStore.loading">
        Auto-Place
      </button>
      <button @click="onAutoRoute" class="btn btn-success" :disabled="!projectStore.currentProject || boardStore.loading">
        Auto-Route
      </button>
      <button @click="onRunDRC" class="btn btn-warning" :disabled="!projectStore.currentProject || drcStore.loading">
        Run DRC
      </button>
      <button @click="onClearRoutes" class="btn btn-danger" :disabled="!projectStore.currentProject">
        Clear Routes
      </button>
    </div>
    <div v-if="boardStore.loading || drcStore.loading" class="toolbar-status">
      Processing...
    </div>

    <div v-if="showCreateDialog" class="modal-overlay" @click.self="showCreateDialog = false">
      <div class="modal">
        <h3>New Project</h3>
        <label>Name: <input v-model="newProject.name" /></label>
        <label>Width (mm): <input type="number" v-model.number="newProject.board_width_mm" /></label>
        <label>Height (mm): <input type="number" v-model.number="newProject.board_height_mm" /></label>
        <label>Layers: <input type="number" v-model.number="newProject.num_layers" min="1" max="6" /></label>
        <div class="modal-actions">
          <button @click="createProject" class="btn btn-primary">Create</button>
          <button @click="showCreateDialog = false" class="btn">Cancel</button>
        </div>
      </div>
    </div>

    <div v-if="showImportDialog" class="modal-overlay" @click.self="showImportDialog = false">
      <div class="modal">
        <h3>Import Netlist (JSON)</h3>
        <textarea v-model="netlistJson" rows="12" placeholder='{"components":[...],"nets":[...]}'></textarea>
        <div class="modal-actions">
          <button @click="doImport" class="btn btn-primary">Import</button>
          <button @click="showImportDialog = false" class="btn">Cancel</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useProjectStore } from '../stores/project'
import { useBoardStore } from '../stores/board'
import { useDrcStore } from '../stores/drc'

const projectStore = useProjectStore()
const boardStore = useBoardStore()
const drcStore = useDrcStore()

const selectedProjectId = ref(0)
const showCreateDialog = ref(false)
const showImportDialog = ref(false)
const netlistJson = ref('')
const newProject = ref({ name: '', board_width_mm: 100, board_height_mm: 100, num_layers: 2 })

onMounted(async () => {
  await projectStore.fetchProjects()
})

async function onProjectChange() {
  if (selectedProjectId.value) {
    await projectStore.selectProject(selectedProjectId.value)
    const pid = selectedProjectId.value
    await Promise.all([
      boardStore.fetchComponents(pid),
      boardStore.fetchNets(pid),
      boardStore.fetchTraces(pid),
      drcStore.fetchViolations(pid),
    ])
  }
}

async function createProject() {
  const p = await projectStore.createProject(newProject.value)
  selectedProjectId.value = p.id
  showCreateDialog.value = false
  newProject.value = { name: '', board_width_mm: 100, board_height_mm: 100, num_layers: 2 }
  await onProjectChange()
}

function onImportNetlist() {
  showImportDialog.value = true
}

async function doImport() {
  if (!projectStore.currentProject) return
  try {
    const data = JSON.parse(netlistJson.value)
    await boardStore.importNetlist(projectStore.currentProject.id, data)
    showImportDialog.value = false
    netlistJson.value = ''
  } catch (e: any) {
    alert('Invalid JSON: ' + e.message)
  }
}

async function onAutoPlace() {
  if (!projectStore.currentProject) return
  await boardStore.runAutoPlacement(projectStore.currentProject.id, {
    algorithm: 'simulated_annealing',
    iterations: 5000,
    cooling_rate: 0.995,
  })
}

async function onAutoRoute() {
  if (!projectStore.currentProject) return
  await boardStore.runAutoRouting(projectStore.currentProject.id, {
    algorithm: 'astar',
    max_rip_reroute_iterations: 10,
    via_cost: 50,
    bend_cost: 5,
    congestion_weight: 2.0,
    net_order_strategy: 'shortest_first',
  })
}

async function onRunDRC() {
  if (!projectStore.currentProject) return
  await drcStore.runDrc(projectStore.currentProject.id)
}

async function onClearRoutes() {
  if (!projectStore.currentProject) return
  await boardStore.clearRouting(projectStore.currentProject.id)
}
</script>

<style scoped>
.toolbar {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 8px 16px;
  background: #0f3460;
  border-bottom: 1px solid #333;
  flex-wrap: wrap;
}
.toolbar-group { display: flex; gap: 8px; align-items: center; }
.project-select {
  padding: 6px 10px;
  background: #1a1a2e;
  color: #e0e0e0;
  border: 1px solid #555;
  border-radius: 4px;
}
.btn {
  padding: 6px 12px;
  border: 1px solid #555;
  background: #2a2a4e;
  color: #e0e0e0;
  border-radius: 4px;
  cursor: pointer;
  font-size: 13px;
}
.btn:hover { background: #3a3a5e; }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-primary { background: #1a73e8; border-color: #1a73e8; }
.btn-primary:hover { background: #1557b0; }
.btn-success { background: #1e8e3e; border-color: #1e8e3e; }
.btn-success:hover { background: #167c34; }
.btn-warning { background: #f9a825; border-color: #f9a825; color: #000; }
.btn-warning:hover { background: #c89100; }
.btn-danger { background: #d93025; border-color: #d93025; }
.btn-danger:hover { background: #b3261e; }
.btn-sm { padding: 4px 8px; font-size: 12px; }
.toolbar-status { color: #f9a825; font-size: 13px; }
.modal-overlay {
  position: fixed; top: 0; left: 0; width: 100%; height: 100%;
  background: rgba(0,0,0,0.6); display: flex; align-items: center; justify-content: center; z-index: 1000;
}
.modal {
  background: #1a1a2e; padding: 24px; border-radius: 8px; min-width: 400px;
  border: 1px solid #444;
}
.modal h3 { margin-bottom: 16px; }
.modal label { display: block; margin-bottom: 10px; font-size: 13px; }
.modal input, .modal textarea {
  width: 100%; padding: 6px 10px; background: #0f3460; color: #e0e0e0;
  border: 1px solid #555; border-radius: 4px; margin-top: 4px;
}
.modal textarea { font-family: monospace; font-size: 12px; }
.modal-actions { display: flex; gap: 8px; margin-top: 16px; justify-content: flex-end; }
</style>
