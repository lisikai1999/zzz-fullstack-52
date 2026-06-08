<template>
  <div class="netlist-editor">
    <h3>Netlist</h3>
    <div v-if="boardStore.nets.length === 0" class="empty-state">
      No nets. Import a netlist from the toolbar.
    </div>
    <div v-else class="net-list">
      <div v-for="net in boardStore.nets" :key="net.id" class="net-item">
        <div class="net-name">{{ net.name }} ({{ net.pins.length }} pins)</div>
        <div class="net-pins">
          <span v-for="pin in net.pins" :key="pin.id" class="pin-badge">
            {{ pin.component_ref }}.{{ pin.pin_number }}
          </span>
        </div>
      </div>
    </div>
    <hr class="divider" />
    <h3>Components ({{ boardStore.components.length }})</h3>
    <div class="component-list">
      <div v-for="comp in boardStore.components" :key="comp.id" class="comp-item">
        <span class="comp-ref">{{ comp.reference }}</span>
        <span class="comp-fp">{{ comp.footprint_name }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useBoardStore } from '../stores/board'
const boardStore = useBoardStore()
</script>

<style scoped>
.netlist-editor { padding: 12px; font-size: 12px; }
h3 { font-size: 13px; margin-bottom: 8px; color: #aaa; text-transform: uppercase; letter-spacing: 0.5px; }
.empty-state { color: #666; font-style: italic; padding: 8px 0; }
.net-list { max-height: 300px; overflow-y: auto; }
.net-item { margin-bottom: 8px; padding: 6px; background: #1a1a2e; border-radius: 4px; border: 1px solid #333; }
.net-name { font-weight: bold; margin-bottom: 4px; color: #4fc3f7; }
.net-pins { display: flex; flex-wrap: wrap; gap: 4px; }
.pin-badge {
  background: #2a2a4e; padding: 2px 6px; border-radius: 3px;
  font-size: 11px; color: #ccc; border: 1px solid #444;
}
.divider { border: none; border-top: 1px solid #333; margin: 12px 0; }
.component-list { max-height: 200px; overflow-y: auto; }
.comp-item { display: flex; justify-content: space-between; padding: 4px 6px; border-bottom: 1px solid #222; }
.comp-ref { font-weight: bold; color: #81c784; }
.comp-fp { color: #888; font-size: 11px; }
</style>
