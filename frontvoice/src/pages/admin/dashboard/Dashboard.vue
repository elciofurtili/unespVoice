<script lang="ts" setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { apiRequest, buildApiUrl, DashboardStatsResponse } from '../../../services/api'

const { push } = useRouter()
const stats = ref<DashboardStatsResponse | null>(null)
const isLoading = ref(false)
const loadError = ref('')

const formatBytes = (bytes: number) => {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  let i = 0
  let val = bytes
  while (val >= 1024 && i < units.length - 1) {
    val /= 1024
    i++
  }
  return `${val.toFixed(i === 0 ? 0 : 2)} ${units[i]}`
}

const apiDocsUrl = computed(() => `${buildApiUrl('')}/docs/`.replace('/api/docs/', '/api/docs/'))
const datasetManifestUrl = computed(() => buildApiUrl('/datasets/export/'))

const loadStats = async () => {
  isLoading.value = true
  loadError.value = ''
  try {
    stats.value = await apiRequest<DashboardStatsResponse>('/dashboard/stats/')
  } catch (err) {
    loadError.value = err instanceof Error ? err.message : 'Unable to reach backend API.'
  } finally {
    isLoading.value = false
  }
}

onMounted(loadStats)
</script>

<template>
  <div class="flex flex-col gap-4">
    <div class="flex flex-col md:flex-row md:items-center justify-between gap-2">
      <div>
        <h1 class="page-title font-bold mb-1">unespVoice Dashboard</h1>
        <p class="text-sm text-secondary">
          Open-source storage and Temporal Track management for Imagined Speech research (<code>.unpv</code>).
        </p>
      </div>
      <div class="flex flex-wrap gap-2">
        <VaButton preset="secondary" icon="refresh" :loading="isLoading" @click="loadStats">Refresh</VaButton>
        <VaButton preset="secondary" icon="article" @click="push({ name: 'all-projects' })">Projects</VaButton>
        <VaButton icon="mic" @click="push({ name: 'all-imagined-speechs' })">Manage .unpv Packages</VaButton>
      </div>
    </div>

    <VaAlert v-if="loadError" color="warning" class="mb-2">
      Backend API unreachable ({{ loadError }}). Start <code>backvoice</code> or run <code>docker compose up</code>.
    </VaAlert>

    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      <VaCard>
        <VaCardContent>
          <div class="text-xs uppercase text-secondary font-semibold">Research Projects</div>
          <div class="text-3xl font-bold mt-1">{{ stats?.total_projects ?? '—' }}</div>
          <div class="text-xs text-secondary mt-1">{{ stats?.active_projects ?? 0 }} active</div>
        </VaCardContent>
      </VaCard>
      <VaCard>
        <VaCardContent>
          <div class="text-xs uppercase text-secondary font-semibold">.unpv Packages</div>
          <div class="text-3xl font-bold mt-1">{{ stats?.total_imagined_speech_files ?? '—' }}</div>
          <div class="text-xs text-secondary mt-1">{{ stats?.total_timelines ?? 0 }} timeline segments</div>
        </VaCardContent>
      </VaCard>
      <VaCard>
        <VaCardContent>
          <div class="text-xs uppercase text-secondary font-semibold">Lossless Storage</div>
          <div class="text-3xl font-bold mt-1">{{ formatBytes(stats?.total_archive_bytes ?? 0) }}</div>
          <div class="text-xs text-secondary mt-1">
            Raw: {{ formatBytes(stats?.total_raw_bytes ?? 0) }} (ratio {{ stats?.compression_ratio ?? 1 }})
          </div>
        </VaCardContent>
      </VaCard>
      <VaCard>
        <VaCardContent>
          <div class="text-xs uppercase text-secondary font-semibold">Organizations & Researchers</div>
          <div class="text-3xl font-bold mt-1">{{ stats?.total_organizations ?? '—' }}</div>
          <div class="text-xs text-secondary mt-1">{{ stats?.total_users ?? 0 }} registered researchers</div>
        </VaCardContent>
      </VaCard>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
      <VaCard>
        <VaCardTitle>EEG Formats Distribution</VaCardTitle>
        <VaCardContent>
          <div
            v-if="!stats || Object.keys(stats.eeg_format_breakdown).length === 0"
            class="text-sm text-secondary"
          >
            No .unpv datasets stored yet. Pack raw EEG + Audio files to populate statistics.
          </div>
          <div v-else class="flex flex-wrap gap-2">
            <VaChip v-for="(count, fmt) in stats.eeg_format_breakdown" :key="fmt" color="info" outline>
              {{ fmt }}: {{ count }}
            </VaChip>
          </div>

          <div class="mt-6 pt-4 border-t border-[var(--va-background-border)] flex flex-wrap gap-2">
            <VaButton size="small" preset="secondary" icon="api" :href="apiDocsUrl" target="_blank">
              OpenAPI / Swagger Docs
            </VaButton>
            <VaButton size="small" preset="secondary" icon="dataset" :href="datasetManifestUrl" target="_blank">
              AI/ML Export Manifest (JSON)
            </VaButton>
          </div>
        </VaCardContent>
      </VaCard>

      <VaCard>
        <VaCardTitle>Unified Queue / Sync Events</VaCardTitle>
        <VaCardContent>
          <div v-if="!stats || stats.recent_events.length === 0" class="text-sm text-secondary">
            No queue events recorded yet.
          </div>
          <div v-else class="flex flex-col gap-2">
            <div
              v-for="ev in stats.recent_events"
              :key="ev.id"
              class="flex items-center justify-between text-sm p-2 rounded bg-[var(--va-background-element)]"
            >
              <div>
                <span class="font-semibold">{{ ev.event_type }}</span>
                <span class="text-xs text-secondary ml-2">{{ ev.entity }} #{{ ev.entity_id }}</span>
              </div>
              <VaBadge :text="ev.status" :color="ev.status === 'published' ? 'success' : 'info'" />
            </div>
          </div>
        </VaCardContent>
      </VaCard>
    </div>
  </div>
</template>
