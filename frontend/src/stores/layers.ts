import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useLayerStore = defineStore('layers', () => {
  const activeLayer = ref(0)
  const visibleSet = ref(new Set<number>([0, 1, 2, 3, 4, 5]))

  function isVisible(layer: number): boolean {
    return visibleSet.value.has(layer)
  }

  function toggleLayer(layer: number) {
    const newSet = new Set(visibleSet.value)
    if (newSet.has(layer)) newSet.delete(layer)
    else newSet.add(layer)
    visibleSet.value = newSet
  }

  function setActive(layer: number) {
    activeLayer.value = layer
  }

  const visibleLayers = computed(() => Array.from(visibleSet.value).sort())

  return { activeLayer, visibleSet, visibleLayers, isVisible, toggleLayer, setActive }
})
