<template>
  <div class="flex flex-col gap-4">
    <div class="flex flex-col md:flex-row md:items-center justify-between gap-2">
      <div>
        <h1 class="page-title mb-1">{{ pageTitle }}</h1>
        <p class="text-sm text-secondary">
          Collaborate across laboratories, manage institutional memberships, and share standardized datasets.
        </p>
      </div>
      <VaButton v-if="mode !== 'solicitations'" icon="add" @click="openCreateModal">New Organization</VaButton>
    </div>

    <VaCard v-if="mode !== 'solicitations'">
      <VaCardContent>
        <div class="flex flex-col md:flex-row gap-3 mb-4 justify-between">
          <VaInput v-model="search" placeholder="Search organizations..." clearable class="w-72">
            <template #prependInner>
              <VaIcon name="search" color="secondary" />
            </template>
          </VaInput>
          <VaButton preset="secondary" icon="refresh" @click="loadData">Refresh</VaButton>
        </div>

        <VaDataTable :items="orgs" :columns="orgColumns" :loading="isLoading" no-data-html="No organizations yet.">
          <template #cell(name)="{ rowData }">
            <div class="font-semibold">{{ rowData.name }}</div>
            <div class="text-xs text-secondary">{{ rowData.description }}</div>
          </template>
          <template #cell(website)="{ rowData }">
            <a v-if="rowData.website" :href="rowData.website" target="_blank" class="text-primary underline text-sm">
              {{ rowData.website }}
            </a>
            <span v-else>—</span>
          </template>
          <template #cell(member_count)="{ rowData }">
            <VaBadge :text="`${rowData.member_count || 0} members`" color="info" />
          </template>
          <template #cell(project_count)="{ rowData }">
            <VaBadge :text="`${rowData.project_count || 0} projects`" color="primary" />
          </template>
          <template #cell(actions)="{ rowData }">
            <div class="flex gap-1 justify-end">
              <VaButton size="small" preset="secondary" icon="group_add" @click="requestJoin(rowData as OrgItem)">
                Request Join
              </VaButton>
              <VaButton size="small" preset="secondary" icon="edit" @click="openEditModal(rowData as OrgItem)" />
            </div>
          </template>
        </VaDataTable>
      </VaCardContent>
    </VaCard>

    <VaCard v-else>
      <VaCardContent>
        <div class="flex justify-between items-center mb-4">
          <h2 class="font-semibold text-base">Membership Solicitations</h2>
          <VaButton preset="secondary" icon="refresh" @click="loadData">Refresh</VaButton>
        </div>
        <VaDataTable
          :items="solicitations"
          :columns="solicitationColumns"
          :loading="isLoading"
          no-data-html="No organization join requests found."
        >
          <template #cell(status)="{ rowData }">
            <VaBadge
              :text="rowData.status"
              :color="rowData.status === 'approved' ? 'success' : rowData.status === 'rejected' ? 'danger' : 'warning'"
            />
          </template>
          <template #cell(actions)="{ rowData }">
            <div v-if="rowData.status === 'pending'" class="flex gap-1 justify-end">
              <VaButton size="small" color="success" @click="handleSolicitation(rowData.id, 'approve')">Approve</VaButton>
              <VaButton size="small" color="danger" preset="secondary" @click="handleSolicitation(rowData.id, 'reject')">
                Reject
              </VaButton>
            </div>
          </template>
        </VaDataTable>
      </VaCardContent>
    </VaCard>

    <VaModal v-model="showOrgModal" size="small" hide-default-actions close-button>
      <h2 class="va-h5 mb-4">{{ editingOrgId ? 'Edit Organization' : 'Create Organization' }}</h2>
      <div class="flex flex-col gap-3">
        <VaInput v-model="orgForm.name" label="Organization Name" required />
        <VaInput v-model="orgForm.email" label="Contact Email" type="email" required />
        <VaInput v-model="orgForm.website" label="Website" placeholder="https://..." />
        <VaTextarea v-model="orgForm.description" label="Description" :min-rows="3" />
      </div>
      <div class="flex justify-end gap-2 mt-6">
        <VaButton preset="secondary" @click="showOrgModal = false">Cancel</VaButton>
        <VaButton :loading="isSaving" @click="saveOrg">Save</VaButton>
      </div>
    </VaModal>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useToast } from 'vuestic-ui'
import { apiRequest, OrganizationSolicitationItem, OrgItem } from '../../services/api'
import { useUserStore } from '../../stores/user-store'

const props = withDefaults(
  defineProps<{
    mode?: 'mine' | 'all' | 'solicitations'
  }>(),
  { mode: 'all' },
)

const { init: notify } = useToast()
const userStore = useUserStore()

const orgs = ref<OrgItem[]>([])
const solicitations = ref<OrganizationSolicitationItem[]>([])
const isLoading = ref(false)
const isSaving = ref(false)
const search = ref('')
const showOrgModal = ref(false)
const editingOrgId = ref<number | null>(null)

const orgForm = reactive({
  name: '',
  email: '',
  website: '',
  description: '',
})

const pageTitle = computed(() => {
  if (props.mode === 'mine') return 'My Organizations'
  if (props.mode === 'solicitations') return 'Organization Solicitations'
  return 'All Organizations'
})

const orgColumns = [
  { key: 'name', label: 'Organization', sortable: true },
  { key: 'email', label: 'Email' },
  { key: 'website', label: 'Website' },
  { key: 'member_count', label: 'Members' },
  { key: 'project_count', label: 'Projects' },
  { key: 'actions', label: ' ' },
]

const solicitationColumns = [
  { key: 'user_name', label: 'Researcher' },
  { key: 'user_email', label: 'Email' },
  { key: 'org_name', label: 'Organization' },
  { key: 'message', label: 'Message' },
  { key: 'status', label: 'Status' },
  { key: 'actions', label: ' ' },
]

const loadData = async () => {
  isLoading.value = true
  try {
    if (props.mode === 'solicitations') {
      solicitations.value = await apiRequest<OrganizationSolicitationItem[]>('/org-solicitations/')
    } else {
      const params = new URLSearchParams()
      if (props.mode === 'mine') params.set('mine', 'true')
      if (search.value.trim()) params.set('search', search.value.trim())
      const qs = params.toString() ? `?${params.toString()}` : ''
      orgs.value = await apiRequest<OrgItem[]>(`/orgs/${qs}`)
    }
  } catch (err) {
    notify({ message: err instanceof Error ? err.message : 'Failed to load organizations', color: 'danger' })
  } finally {
    isLoading.value = false
  }
}

const openCreateModal = () => {
  editingOrgId.value = null
  orgForm.name = ''
  orgForm.email = ''
  orgForm.website = ''
  orgForm.description = ''
  showOrgModal.value = true
}

const openEditModal = (org: OrgItem) => {
  editingOrgId.value = org.id
  orgForm.name = org.name
  orgForm.email = org.email
  orgForm.website = org.website
  orgForm.description = org.description
  showOrgModal.value = true
}

const saveOrg = async () => {
  if (!orgForm.name.trim() || !orgForm.email.trim()) {
    notify({ message: 'Name and email are required.', color: 'warning' })
    return
  }
  isSaving.value = true
  try {
    if (editingOrgId.value) {
      await apiRequest(`/orgs/${editingOrgId.value}/`, { method: 'PATCH', body: JSON.stringify(orgForm) })
      notify({ message: 'Organization updated', color: 'success' })
    } else {
      await apiRequest('/orgs/', { method: 'POST', body: JSON.stringify(orgForm) })
      notify({ message: 'Organization created', color: 'success' })
    }
    showOrgModal.value = false
    await loadData()
  } catch (err) {
    notify({ message: err instanceof Error ? err.message : 'Failed to save organization', color: 'danger' })
  } finally {
    isSaving.value = false
  }
}

const requestJoin = async (org: OrgItem) => {
  if (!userStore.userId) {
    notify({ message: 'Please log in first to request organization membership.', color: 'warning' })
    return
  }
  try {
    await apiRequest('/org-solicitations/', {
      method: 'POST',
      body: JSON.stringify({
        user: userStore.userId,
        org: org.id,
        message: 'Requesting research collaboration access.',
      }),
    })
    notify({ message: `Join request sent to ${org.name}`, color: 'success' })
  } catch (err) {
    notify({ message: err instanceof Error ? err.message : 'Failed to send request', color: 'danger' })
  }
}

const handleSolicitation = async (id: number, decision: 'approve' | 'reject') => {
  try {
    await apiRequest(`/org-solicitations/${id}/${decision}/`, { method: 'POST' })
    notify({ message: `Solicitation ${decision}d`, color: 'success' })
    await loadData()
  } catch (err) {
    notify({ message: err instanceof Error ? err.message : 'Action failed', color: 'danger' })
  }
}

watch([search, () => props.mode], () => {
  loadData()
})

onMounted(() => {
  loadData()
})
</script>
