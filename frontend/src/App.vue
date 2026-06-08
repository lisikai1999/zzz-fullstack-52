<template>
  <div class="app-layout">
    <ToolBar />
    <div class="main-content">
      <div class="left-panel">
        <NetlistEditor />
      </div>
      <div class="center-panel">
        <BoardCanvas />
      </div>
      <div class="right-panel">
        <LayerSwitcher />
        <DRCPanel />
      </div>
    </div>
    <StatusBar />
  </div>
</template>

<script setup lang="ts">
import ToolBar from './components/ToolBar.vue'
import BoardCanvas from './components/BoardCanvas.vue'
import NetlistEditor from './components/NetlistEditor.vue'
import LayerSwitcher from './components/LayerSwitcher.vue'
import DRCPanel from './components/DRCPanel.vue'
import StatusBar from './components/StatusBar.vue'
</script>

<style>
.app-layout {
  display: flex;
  flex-direction: column;
  height: 100vh;
  background: #1a1a2e;
  color: #e0e0e0;
}
.main-content {
  display: flex;
  flex: 1;
  overflow: hidden;
}
.left-panel {
  width: 250px;
  border-right: 1px solid #333;
  overflow-y: auto;
  background: #16213e;
}
.center-panel {
  flex: 1;
  position: relative;
  overflow: hidden;
}
.right-panel {
  width: 280px;
  border-left: 1px solid #333;
  overflow-y: auto;
  background: #16213e;
  display: flex;
  flex-direction: column;
}
</style>
