<template>
  <div class="flex flex-col gap-4">
    <div class="flex flex-col md:flex-row md:items-center justify-between gap-2">
      <div>
        <h1 class="page-title mb-1">{{ mineOnly ? 'My Projects' : 'All Projects' }}</h1>
        <p class="text-sm text-secondary">
          Manage imagined speech studies, articles, and linked <code>.unpv</code> raw signal packages.
        </p>
      </div>
      <VaButton icon="add" @click="openCreateModal">Add Project</VaButton>
    </div>

    <VaCard>
      <VaCardContent>
        <div class="flex flex-col md:flex-row gap-3 mb-4 justify-between items-start md:items-center">
          <div class="flex flex-wrap gap-2 items-center">
            <VaButtonToggle
              v-model="statusFilter"
              color="background-element"
              border-color="background-element"
              :options="[
                { label: 'All', value: '' },
                { label: 'Active', value: 'active' },
                { label: 'Inactive', value: 'inactive' },
              ]"
            />
            <VaInput v-model="search" placeholder="Search title, resume, authors..." clearable class="w-72">
              <template #prependInner>
                <VaIcon name="search" color="secondary" />
              </template>
            </VaInput>
          </div>
          <VaButton preset="secondary" icon="refresh" @click="loadProjects">Refresh</VaButton>
        </div>

        <VaDataTable
          :items="projects"
          :columns="columns"
          :loading="isLoading"
          no-data-html="No projects found. Click 'Add Project' to create your first Imagined Speech study."
        >
          <template #cell(title)="{ rowData }">
            <div class="font-semibold">{{ rowData.title }}</div>
            <div class="text-xs text-secondary line-clamp-1">{{ rowData.resume }}</div>
          </template>
          <template #cell(authors)="{ rowData }">
            <span class="text-sm">{{ rowData.authors || rowData.user_name || '—' }}</span>
          </template>
          <template #cell(org_name)="{ rowData }">
            <span class="text-sm">{{ rowData.org_name || 'Independent' }}</span>
          </template>
          <template #cell(files_count)="{ rowData }">
            <VaBadge :text="`${rowData.files_count || 0} .unpv`" color="info" />
          </template>
          <template #cell(status)="{ rowData }">
            <VaBadge
              :text="rowData.status === 'active' ? 'Active' : 'Inactive'"
              :color="rowData.status === 'active' ? 'success' : 'secondary'"
            />
          </template>
          <template #cell(actions)="{ rowData }">
            <div class="flex gap-1 justify-end">
              <VaButton
                size="small"
                preset="secondary"
                icon="visibility"
                title="Inspect project & .unpv files"
                @click="openDetailModal(rowData as ResearchProjectItem)"
              />
              <VaButton
                size="small"
                preset="secondary"
                icon="edit"
                title="Edit project"
                @click="openEditModal(rowData as ResearchProjectItem)"
              />
              <VaButton
                size="small"
                preset="plain"
                color="danger"
                icon="delete"
                title="Delete project"
                @click="deleteProject(rowData as ResearchProjectItem)"
              />
            </div>
          </template>
        </VaDataTable>
      </VaCardContent>
    </VaCard>

    <!-- Create / Edit Project Modal (Figure 3.7) -->
    <VaModal v-model="showFormModal" size="medium" hide-default-actions close-button>
      <h2 class="va-h5 mb-4">{{ editingId ? 'Edit Project' : 'Add Project' }}</h2>
      <div class="flex flex-col gap-3">
        <VaInput v-model="form.title" label="Title" placeholder="Imagined speech project title" required />
        <VaInput v-model="form.resume" label="Resume (Short Summary)" placeholder="Brief overview of the dataset" />
        <VaTextarea
          v-model="form.article"
          label="Article / Protocol Notes"
          :min-rows="4"
          placeholder="Describe acquisition protocol, electrode placement, or citation..."
        />
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
          <VaInput v-model="form.authors" label="Authors" placeholder="Author A; Author B" />
          <VaSelect
            v-model="form.org"
            label="Organization"
            :options="orgOptions"
            text-by="text"
            value-by="value"
            clearable
          />
        </div>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
          <VaSelect
            v-model="form.status"
            label="Status"
            :options="[
              { text: 'Active', value: 'active' },
              { text: 'Inactive', value: 'inactive' },
            ]"
            text-by="text"
            value-by="value"
          />
          <div>
            <label class="block text-xs font-semibold mb-1 text-primary">Article / Protocol Attachment (optional)</label>
            <input type="file" class="w-full text-sm" @change="onAttachmentSelected" />
          </div>
        </div>
      </div>

      <div class="flex justify-between items-center mt-6">
        <VaButton preset="secondary" icon="timeline" @click="goToImaginedSpeech">
          Manage .unpv & Timelines
        </VaButton>
        <div class="flex gap-2">
          <VaButton preset="secondary" @click="showFormModal = false">Cancel</VaButton>
          <VaButton :loading="isSaving" @click="saveProject">Save</VaButton>
        </div>
      </div>
    </VaModal>

    <!-- Project Details Modal -->
    <VaModal v-model="showDetailModal" size="large" hide-default-actions close-button>
      <template v-if="detailProject">
        <h2 class="va-h5 mb-1">{{ detailProject.title }}</h2>
        <p class="text-sm text-secondary mb-3">{{ detailProject.resume }}</p>
        <div class="flex flex-wrap gap-2 mb-4">
          <VaBadge :text="detailProject.status" :color="detailProject.status === 'active' ? 'success' : 'secondary'" />
          <VaBadge v-if="detailProject.org_name" :text="detailProject.org_name" color="info" />
          <VaBadge v-if="detailProject.authors" :text="`Authors: ${detailProject.authors}`" color="primary" />
        </div>
        <div class="p-3 rounded bg-[var(--va-background-element)] text-sm whitespace-pre-wrap mb-4">
          {{ detailProject.article || 'No article description provided.' }}
        </div>
        <h3 class="font-semibold text-base mb-2">
          Linked .unpv Packages ({{ detailProject.imagined_speech_files?.length || 0 }})
        </h3>
        <div
          v-if="!detailProject.imagined_speech_files || detailProject.imagined_speech_files.length === 0"
          class="text-sm text-secondary mb-4"
        >
          No .unpv packages attached to this project yet.
        </div>
        <div v-else class="flex flex-col gap-2 mb-4">
          <div
            v-for="pkg in detailProject.imagined_speech_files"
            :key="pkg.id"
            class="flex items-center justify-between p-2 rounded border border-[var(--va-background-border)]"
          >
            <div>
              <div class="font-semibold text-sm">{{ pkg.name }}</div>
              <div class="text-xs text-secondary">
                EEG: {{ pkg.eeg_filename }} ({{ pkg.eeg_format }}) • Audio: {{ pkg.audio_filename }} •
                {{ pkg.timelines?.length || 0 }} timeline segments
              </div>
            </div>
            <div class="flex gap-2">
              <VaButton
                size="small"
                preset="secondary"
                icon="download"
                :href="buildApiUrl(`/imagined-speech-files/${pkg.id}/download/`)"
                target="_blank"
              >
                .unpv
              </VaButton>
            </div>
          </div>
        </div>
        <div class="flex justify-end">
          <VaButton @click="showDetailModal = false">Close</VaButton>
        </div>
      </template>
    </VaModal>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useModal, useToast } from 'vuestic-ui'
import { apiRequest, buildApiUrl, OrgItem, ResearchProjectItem } from '../../services/api'

const props = withDefaults(
  defineProps<{
    mineOnly?: boolean
  }>(),
  { mineOnly: false },
)

const { push } = useRouter()
const { init: notify } = useToast()
const { confirm } = useModal()

const projects = ref<ResearchProjectItem[]>([])
const orgOptions = ref<Array<{ text: string; value: number }>>([])
const isLoading = ref(false)
const isSaving = ref(false)
const search = ref('')
const statusFilter = ref('')

const showFormModal = ref(false)
const showDetailModal = ref(false)
const editingId = ref<number | null>(null)
const detailProject = ref<ResearchProjectItem | null>(null)

const form = reactive({
  title: '',
  resume: '',
  article: '',
  authors: '',
  status: 'active' as 'active' | 'inactive',
  org: null as number | null,
  attachment: null as File | null,
})

const columns = [
  { key: 'title', label: 'Project', sortable: true },
  { key: 'authors', label: 'Authors / Owner' },
  { key: 'org_name', label: 'Organization' },
  { key: 'files_count', label: 'Datasets' },
  { key: 'status', label: 'Status', sortable: true },
  { key: 'actions', label: ' ' },
]

const loadOrgs = async () => {
  try {
    const orgs = await apiRequest<OrgItem[]>('/orgs/')
    orgOptions.value = orgs.map((o) => ({ text: o.name, value: o.id }))
  } catch {
    orgOptions.value = []
  }
}

const loadProjects = async () => {
  isLoading.value = true
  try {
    const params = new URLSearchParams()
    if (props.mineOnly) params.set('mine', 'true')
    if (statusFilter.value) params.set('status', statusFilter.value)
    if (search.value.trim()) params.set('search', search.value.trim())
    const qs = params.toString() ? `?${params.toString()}` : ''
    projects.value = await apiRequest<ResearchProjectItem[]>(`/projects/${qs}`)
  } catch (err) {
    notify({ message: err instanceof Error ? err.message : 'Failed to load projects', color: 'danger' })
  } finally {
    isLoading.value = false
  }
}

const openCreateModal = () => {
  editingId.value = null
  form.title = ''
  form.resume = ''
  form.article = ''
  form.authors = ''
  form.status = 'active'
  form.org = null
  form.attachment = null
  showFormModal.value = true
}

const openEditModal = (project: ResearchProjectItem) => {
  editingId.value = project.id
  form.title = project.title
  form.resume = project.resume
  form.article = project.article
  form.authors = project.authors
  form.status = project.status
  form.org = project.org
  form.attachment = null
  showFormModal.value = true
}

const openDetailModal = (project: ResearchProjectItem) => {
  detailProject.value = project
  showDetailModal.value = true
}

const onAttachmentSelected = (event: Event) => {
  const input = event.target as HTMLInputElement
  form.attachment = input.files?.[0] ?? null
}

const saveProject = async () => {
  if (!form.title.trim() || !form.resume.trim()) {
    notify({ message: 'Title and Resume are required.', color: 'warning' })
    return
  }
  isSaving.value = true
  try {
    const fd = new FormData()
    fd.append('title', form.title.trim())
    fd.append('resume', form.resume.trim())
    fd.append('article', form.article)
    fd.append('authors', form.authors.trim())
    fd.append('status', form.status)
    if (form.org) fd.append('org', String(form.org))
    if (form.attachment) fd.append('attachment', form.attachment)

    if (editingId.value) {
      await apiRequest(`/projects/${editingId.value}/`, { method: 'PATCH', body: fd })
      notify({ message: 'Project updated', color: 'success' })
    } else {
      await apiRequest('/projects/', { method: 'POST', body: fd })
      notify({ message: 'Project created', color: 'success' })
    }
    showFormModal.value = false
    await loadProjects()
  } catch (err) {
    notify({ message: err instanceof Error ? err.message : 'Failed to save project', color: 'danger' })
  } finally {
    isSaving.value = false
  }
}

const deleteProject = async (project: ResearchProjectItem) => {
  const ok = await confirm({
    title: 'Delete Project',
    message: `Are you sure you want to delete "${project.title}"?`,
    okText: 'Delete',
    size: 'small',
  })
  if (!ok) return
  try {
    await apiRequest(`/projects/${project.id}/`, { method: 'DELETE' })
    notify({ message: 'Project deleted', color: 'success' })
    await loadProjects()
  } catch (err) {
    notify({ message: err instanceof Error ? err.message : 'Failed to delete project', color: 'danger' })
  }
}

const goToImaginedSpeech = () => {
  showFormModal.value = false
  push({ name: 'all-imagined-speechs' })
}

watch([search, statusFilter, () => props.mineOnly], () => {
  loadProjects()
})

onMounted(() => {
  loadOrgs()
  loadProjects()
})
</script>
