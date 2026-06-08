<template>
  <div class="layer-switcher">
    <h3>Layers</h3>
    <div v-for="(name, layer) in layerNames" :key="layer" class="layer-row">
      <input type="checkbox" :checked="layerStore.isVisible(Number(layer))" @change="layerStore.toggleLayer(Number(layer))" />
      <span class="color-swatch" :style="{ background: getLayerColor(Number(layer)) }"></span>
      <span class="layer-name" :class="{ active: layerStore.activeLayer === Number(layer) }" @click="layerStore.setActive(Number(layer))">
        {{ name }}
      </span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { getLayerColor, LAYER_NAMES } from '../utils/colors'
import { useProjectStore } from '../stores/project'
import { useLayerStore } from '../stores/layers'

const projectStore = useProjectStore()
const layerStore = useLayerStore()

const layerNames = computed(() => {
  const numLayers = projectStore.currentProject?.num_layers || 2
  const result: Record<number, string> = {}
  for (let i = 0; i < numLayers; i++) {
    result[i] = LAYER_NAMES[i] || `Layer ${i}`
  }
  return result
})
</script>

<style scoped>
.layer-switcher { padding: 12px; }
h3 { font-size: 13px; margin-bottom: 8px; color: #aaa; text-transform: uppercase; letter-spacing: 0.5px; }
.layer-row { display: flex; align-items: center; gap: 8px; padding: 4px 0; }
.color-swatch { width: 12px; height: 12px; border-radius: 2px; border: 1px solid #555; }
.layer-name { font-size: 12px; cursor: pointer; }
.layer-name.active { font-weight: bold; color: #fff; text-decoration: underline; }
input[type="checkbox"] { accent-color: #1a73e8; }
</style>
