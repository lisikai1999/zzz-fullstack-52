import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from '../api/index'
import type { Project } from '../types'

export const useProjectStore = defineStore('project', () => {
  const projects = ref<Project[]>([])
  const currentProject = ref<Project | null>(null)
  const loading = ref(false)

  async function fetchProjects() {
    const res = await api.get('/projects')
    projects.value = res.data
  }

  async function createProject(data: Partial<Project>) {
    const res = await api.post('/projects', data)
    projects.value.push(res.data)
    currentProject.value = res.data
    return res.data
  }

  async function selectProject(id: number) {
    const res = await api.get(`/projects/${id}`)
    currentProject.value = res.data
  }

  async function deleteProject(id: number) {
    await api.delete(`/projects/${id}`)
    projects.value = projects.value.filter(p => p.id !== id)
    if (currentProject.value?.id === id) currentProject.value = null
  }

  return { projects, currentProject, loading, fetchProjects, createProject, selectProject, deleteProject }
})
