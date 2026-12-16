<template>
  <div class="flex flex-col gap-4">
    <div class="flex flex-col md:flex-row md:items-center justify-between gap-2">
      <div>
        <h1 class="page-title mb-1">{{ mineOnly ? 'My .unpv Packages' : 'All Imagined Speech (.unpv) Packages' }}</h1>
        <p class="text-sm text-secondary">
          Lossless containers uniting untouched raw EEG signals, recorded audio, and XML Temporal Track metadata.
        </p>
      </div>
      <div class="flex flex-wrap gap-2">
        <VaButton preset="secondary" icon="upload_file" @click="openUploadUnpvModal">Upload .unpv</VaButton>
        <VaButton icon="add" @click="openPackModal">Pack New .unpv</VaButton>
      </div>
    </div>

    <VaCard>
      <VaCardContent>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-3 mb-4">
          <VaInput v-model="search" placeholder="Search by package, EEG, audio, device..." clearable>
            <template #prependInner>
              <VaIcon name="search" color="secondary" />
            </template>
          </VaInput>
          <VaSelect
            v-model="eegFormatFilter"
            label="EEG Format"
            clearable
            :options="['.EDF', '.EDF+', '.BDF', '.CDF', '.MAT', '.TXT', '.CSV']"
          />
          <div class="flex items-end justify-end">
            <VaButton preset="secondary" icon="refresh" @click="loadFiles">Refresh</VaButton>
          </div>
        </div>

        <VaDataTable
          :items="files"
          :columns="columns"
          :loading="isLoading"
          no-data-html="No .unpv packages found. Pack raw EEG + Audio files or upload an existing .unpv package."
        >
          <template #cell(name)="{ rowData }">
            <div class="font-semibold">{{ rowData.name }}</div>
            <div class="text-xs text-secondary">{{ rowData.project_title || 'Unassigned Project' }}</div>
          </template>
          <template #cell(eeg_filename)="{ rowData }">
            <div class="flex items-center gap-2">
              <VaBadge :text="rowData.eeg_format || 'RAW'" color="info" />
              <span class="text-sm">{{ rowData.eeg_filename }}</span>
            </div>
            <div v-if="rowData.eeg_device" class="text-xs text-secondary">Device: {{ rowData.eeg_device }}</div>
          </template>
          <template #cell(audio_filename)="{ rowData }">
            <div class="flex items-center gap-2">
              <VaBadge :text="rowData.audio_format || 'AUDIO'" color="primary" />
              <span class="text-sm">{{ rowData.audio_filename }}</span>
            </div>
          </template>
          <template #cell(timelines)="{ rowData }">
            <VaBadge :text="`${rowData.timelines?.length || 0} segments`" color="success" />
          </template>
          <template #cell(total_size)="{ rowData }">
            <div>{{ rowData.total_size }}</div>
            <div class="text-xs text-secondary">{{ rowData.compression }}</div>
          </template>
          <template #cell(actions)="{ rowData }">
            <div class="flex gap-1 justify-end">
              <VaButton
                size="small"
                preset="secondary"
                icon="timeline"
                title="Inspect & Edit Timelines"
                @click="openInspectModal(rowData as ImaginedSpeechFileItem)"
              />
              <VaButton
                size="small"
                preset="secondary"
                icon="download"
                title="Download .unpv"
                :href="buildApiUrl(`/imagined-speech-files/${rowData.id}/download/`)"
                target="_blank"
              />
              <VaButton
                size="small"
                preset="plain"
                color="danger"
                icon="delete"
                title="Delete package"
                @click="deletePackage(rowData as ImaginedSpeechFileItem)"
              />
            </div>
          </template>
        </VaDataTable>
      </VaCardContent>
    </VaCard>

    <!-- Pack New .unpv Modal -->
    <VaModal v-model="showPackModal" size="large" hide-default-actions close-button>
      <h2 class="va-h5 mb-2">Pack Raw Signals into .unpv Container</h2>
      <p class="text-sm text-secondary mb-4">
        Raw EEG and Audio files are stored untouched inside a lossless archive alongside <code>metadata.xml</code>.
      </p>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-3 mb-4">
        <VaInput v-model="packForm.name" label="Package Name (.unpv)" placeholder="e.g. subject01_vowels" />
        <VaSelect
          v-model="packForm.project"
          label="Project"
          :options="projectOptions"
          text-by="text"
          value-by="value"
          clearable
        />
        <VaInput v-model="packForm.eeg_device" label="EEG Device (optional)" placeholder="e.g. Neurosoft, Emsa TIEEG" />
        <VaSelect
          v-model="packForm.compression"
          label="Lossless Compression"
          :options="[
            { text: 'DEFLATE (Standard Lossless)', value: 'deflate' },
            { text: 'LZMA (High Ratio Lossless)', value: 'lzma' },
            { text: 'STORED (Uncompressed Lossless)', value: 'stored' },
          ]"
          text-by="text"
          value-by="value"
        />
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
        <div class="p-3 rounded border border-[var(--va-background-border)]">
          <label class="block text-sm font-semibold mb-2">Raw EEG File (.edf, .bdf, .cdf, .mat, .csv, .txt)</label>
          <input type="file" class="w-full text-sm" @change="onEegSelected" />
        </div>
        <div class="p-3 rounded border border-[var(--va-background-border)]">
          <label class="block text-sm font-semibold mb-2">Raw Audio File (.wav, .flac, .ogg, .mp3)</label>
          <input type="file" class="w-full text-sm" @change="onAudioSelected" />
        </div>
      </div>

      <h3 class="font-semibold text-base mb-2">Temporal Track (Trilha Temporal)</h3>
      <TimelineEditor v-model="packForm.timelines" />

      <div class="flex justify-end gap-2 mt-6">
        <VaButton preset="secondary" @click="showPackModal = false">Cancel</VaButton>
        <VaButton :loading="isSaving" @click="submitPack">Create .unpv Package</VaButton>
      </div>
    </VaModal>

    <!-- Upload Existing .unpv Modal -->
    <VaModal v-model="showUploadModal" size="small" hide-default-actions close-button>
      <h2 class="va-h5 mb-2">Upload Existing .unpv Package</h2>
      <p class="text-sm text-secondary mb-4">
        The server validates the ZIP container, <code>metadata.xml</code> schema, and SHA-256 raw payload checksums.
      </p>
      <VaSelect
        v-model="uploadForm.project"
        label="Assign to Project (optional)"
        :options="projectOptions"
        text-by="text"
        value-by="value"
        clearable
        class="mb-4"
      />
      <input type="file" accept=".unpv,.zip" class="w-full text-sm mb-4" @change="onUnpvSelected" />
      <div class="flex justify-end gap-2">
        <VaButton preset="secondary" @click="showUploadModal = false">Cancel</VaButton>
        <VaButton :loading="isSaving" @click="submitUploadUnpv">Upload & Validate</VaButton>
      </div>
    </VaModal>

    <!-- Inspect & Timeline Editor Modal -->
    <VaModal v-model="showInspectModal" size="large" hide-default-actions close-button>
      <template v-if="selectedFile">
        <div class="flex flex-col md:flex-row md:items-center justify-between gap-2 mb-4">
          <div>
            <h2 class="va-h5 mb-1">{{ selectedFile.name }}</h2>
            <p class="text-xs text-secondary break-all">SHA-256: {{ selectedFile.sha256 }}</p>
          </div>
          <div class="flex flex-wrap gap-2">
            <VaButton
              size="small"
              preset="secondary"
              icon="download"
              :href="buildApiUrl(`/imagined-speech-files/${selectedFile.id}/download/`)"
              target="_blank"
            >
              .unpv
            </VaButton>
            <VaButton
              size="small"
              preset="secondary"
              icon="psychology"
              :href="buildApiUrl(`/imagined-speech-files/${selectedFile.id}/raw/eeg/`)"
              target="_blank"
            >
              Raw EEG
            </VaButton>
            <VaButton
              size="small"
              preset="secondary"
              icon="graphic_eq"
              :href="buildApiUrl(`/imagined-speech-files/${selectedFile.id}/raw/audio/`)"
              target="_blank"
            >
              Raw Audio
            </VaButton>
            <VaButton
              size="small"
              preset="secondary"
              icon="code"
              :href="buildApiUrl(`/imagined-speech-files/${selectedFile.id}/metadata-xml/`)"
              target="_blank"
            >
              metadata.xml
            </VaButton>
          </div>
        </div>

        <VaTabs v-model="inspectTab" class="mb-4">
          <template #tabs>
            <VaTab name="timelines">Temporal Track (Timelines)</VaTab>
            <VaTab name="xml">metadata.xml</VaTab>
          </template>
        </VaTabs>

        <div v-if="inspectTab === 'timelines'">
          <TimelineEditor v-model="editableTimelines" />
          <div class="flex justify-end gap-2 mt-4">
            <VaButton preset="secondary" @click="showInspectModal = false">Close</VaButton>
            <VaButton :loading="isSaving" @click="saveTimelines">Save Timelines & Sync XML</VaButton>
          </div>
        </div>

        <div v-else>
          <pre class="p-3 rounded bg-[var(--va-background-element)] text-xs overflow-auto max-h-96">{{
            selectedFile.metadata_xml
          }}</pre>
        </div>
      </template>
    </VaModal>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref, watch } from 'vue'
import { useModal, useToast } from 'vuestic-ui'
import {
  apiRequest,
  buildApiUrl,
  ImaginedSpeechFileItem,
  ResearchProjectItem,
  TimelineItem,
} from '../../services/api'
import TimelineEditor from './TimelineEditor.vue'

const props = withDefaults(
  defineProps<{
    mineOnly?: boolean
  }>(),
  { mineOnly: false },
)

const { init: notify } = useToast()
const { confirm } = useModal()

const files = ref<ImaginedSpeechFileItem[]>([])
const projectOptions = ref<Array<{ text: string; value: number }>>([])
const isLoading = ref(false)
const isSaving = ref(false)
const search = ref('')
const eegFormatFilter = ref<string | null>(null)

const showPackModal = ref(false)
const showUploadModal = ref(false)
const showInspectModal = ref(false)
const inspectTab = ref<'timelines' | 'xml'>('timelines')
const selectedFile = ref<ImaginedSpeechFileItem | null>(null)
const editableTimelines = ref<TimelineItem[]>([])

const packForm = reactive({
  name: '',
  project: null as number | null,
  eeg_device: '',
  compression: 'deflate',
  eegFile: null as File | null,
  audioFile: null as File | null,
  timelines: [
    {
      timeline_name: 'Timeline #01',
      track_type: 'aligned',
      label: '',
      audio_label: 'AUDIO 01',
      eeg_label: 'EEG 01',
      modality: 'imagined',
      start_time: '00:00:02',
      end_time: '00:00:05',
      order: 1,
    },
  ] as TimelineItem[],
})

const uploadForm = reactive({
  project: null as number | null,
  unpvFile: null as File | null,
})

const columns = [
  { key: 'name', label: 'Package (.unpv)', sortable: true },
  { key: 'eeg_filename', label: 'Raw EEG' },
  { key: 'audio_filename', label: 'Raw Audio' },
  { key: 'timelines', label: 'Timelines' },
  { key: 'total_size', label: 'Raw Size' },
  { key: 'creation_date', label: 'Created', sortable: true },
  { key: 'actions', label: ' ' },
]

const loadProjects = async () => {
  try {
    const res = await apiRequest<ResearchProjectItem[]>('/projects/')
    projectOptions.value = res.map((p) => ({ text: p.title, value: p.id }))
  } catch {
    projectOptions.value = []
  }
}

const loadFiles = async () => {
  isLoading.value = true
  try {
    const params = new URLSearchParams()
    if (props.mineOnly) params.set('mine', 'true')
    if (search.value.trim()) params.set('search', search.value.trim())
    if (eegFormatFilter.value) params.set('eeg_format', eegFormatFilter.value)
    const qs = params.toString() ? `?${params.toString()}` : ''
    files.value = await apiRequest<ImaginedSpeechFileItem[]>(`/imagined-speech-files/${qs}`)
  } catch (err) {
    notify({ message: err instanceof Error ? err.message : 'Failed to load .unpv files', color: 'danger' })
  } finally {
    isLoading.value = false
  }
}

const openPackModal = () => {
  showPackModal.value = true
}

const openUploadUnpvModal = () => {
  showUploadModal.value = true
}

const openInspectModal = (item: ImaginedSpeechFileItem) => {
  selectedFile.value = item
  editableTimelines.value = (item.timelines || []).map((t) => ({ ...t }))
  inspectTab.value = 'timelines'
  showInspectModal.value = true
}

const onEegSelected = (event: Event) => {
  const input = event.target as HTMLInputElement
  packForm.eegFile = input.files?.[0] ?? null
}

const onAudioSelected = (event: Event) => {
  const input = event.target as HTMLInputElement
  packForm.audioFile = input.files?.[0] ?? null
}

const onUnpvSelected = (event: Event) => {
  const input = event.target as HTMLInputElement
  uploadForm.unpvFile = input.files?.[0] ?? null
}

const submitPack = async () => {
  if (!packForm.eegFile || !packForm.audioFile) {
    notify({ message: 'Please select both a raw EEG file and a raw Audio file.', color: 'warning' })
    return
  }
  isSaving.value = true
  try {
    const fd = new FormData()
    if (packForm.name.trim()) fd.append('name', packForm.name.trim())
    if (packForm.project) fd.append('project', String(packForm.project))
    if (packForm.eeg_device.trim()) fd.append('eeg_device', packForm.eeg_device.trim())
    fd.append('compression', packForm.compression)
    fd.append('eeg_file', packForm.eegFile)
    fd.append('audio_file', packForm.audioFile)
    fd.append('timelines', JSON.stringify(packForm.timelines))

    await apiRequest('/imagined-speech-files/pack/', { method: 'POST', body: fd })
    notify({ message: '.unpv package created and verified successfully', color: 'success' })
    showPackModal.value = false
    packForm.name = ''
    packForm.eegFile = null
    packForm.audioFile = null
    await loadFiles()
  } catch (err) {
    notify({ message: err instanceof Error ? err.message : 'Failed to pack .unpv', color: 'danger' })
  } finally {
    isSaving.value = false
  }
}

const submitUploadUnpv = async () => {
  if (!uploadForm.unpvFile) {
    notify({ message: 'Please select a .unpv file.', color: 'warning' })
    return
  }
  isSaving.value = true
  try {
    const fd = new FormData()
    fd.append('unpv_file', uploadForm.unpvFile)
    if (uploadForm.project) fd.append('project', String(uploadForm.project))
    await apiRequest('/imagined-speech-files/upload-unpv/', { method: 'POST', body: fd })
    notify({ message: '.unpv package validated and imported', color: 'success' })
    showUploadModal.value = false
    uploadForm.unpvFile = null
    await loadFiles()
  } catch (err) {
    notify({ message: err instanceof Error ? err.message : 'Invalid .unpv file', color: 'danger' })
  } finally {
    isSaving.value = false
  }
}

const saveTimelines = async () => {
  if (!selectedFile.value) return
  isSaving.value = true
  try {
    const updated = await apiRequest<ImaginedSpeechFileItem>(
      `/imagined-speech-files/${selectedFile.value.id}/timelines/`,
      {
        method: 'PUT',
        body: JSON.stringify({ timelines: editableTimelines.value }),
      },
    )
    selectedFile.value = updated
    editableTimelines.value = (updated.timelines || []).map((t) => ({ ...t }))
    notify({ message: 'Timelines saved and metadata.xml updated inside .unpv', color: 'success' })
    await loadFiles()
  } catch (err) {
    notify({ message: err instanceof Error ? err.message : 'Failed to update timelines', color: 'danger' })
  } finally {
    isSaving.value = false
  }
}

const deletePackage = async (item: ImaginedSpeechFileItem) => {
  const ok = await confirm({
    title: 'Delete .unpv Package',
    message: `Are you sure you want to delete "${item.name}"?`,
    okText: 'Delete',
    size: 'small',
  })
  if (!ok) return
  try {
    await apiRequest(`/imagined-speech-files/${item.id}/`, { method: 'DELETE' })
    notify({ message: 'Package deleted', color: 'success' })
    await loadFiles()
  } catch (err) {
    notify({ message: err instanceof Error ? err.message : 'Failed to delete package', color: 'danger' })
  }
}

watch([search, eegFormatFilter, () => props.mineOnly], () => {
  loadFiles()
})

onMounted(() => {
  loadProjects()
  loadFiles()
})
</script>
