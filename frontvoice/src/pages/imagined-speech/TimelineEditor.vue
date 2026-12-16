<template>
  <div class="flex flex-col gap-4">
    <div v-if="timelineNames.length === 0" class="text-sm text-secondary py-2">
      No temporal track segments yet. Click "Add new timeline" to link audio and EEG intervals.
    </div>

    <VaCard v-for="tlName in timelineNames" :key="tlName" outlined class="border border-[var(--va-background-border)]">
      <VaCardContent class="flex flex-col gap-3">
        <div class="flex items-center justify-between">
          <div class="font-semibold text-base">{{ tlName }}</div>
          <VaButton size="small" preset="secondary" icon="add" @click="addSegmentToTimeline(tlName)">
            Add new time
          </VaButton>
        </div>

        <div
          v-for="(seg, idx) in segmentsFor(tlName)"
          :key="`${tlName}-${idx}`"
          class="grid grid-cols-1 md:grid-cols-12 gap-2 items-end p-3 rounded bg-[var(--va-background-element)]"
        >
          <div class="md:col-span-2 flex gap-1 items-center pb-1">
            <VaBadge :text="seg.audio_label || `AUDIO ${String(idx + 1).padStart(2, '0')}`" color="primary" />
            <VaBadge :text="seg.eeg_label || `EEG ${String(idx + 1).padStart(2, '0')}`" color="info" />
          </div>
          <VaInput
            v-model="seg.start_time"
            class="md:col-span-2"
            label="Start (HH:MM:SS)"
            placeholder="00:00:02"
          />
          <VaInput
            v-model="seg.end_time"
            class="md:col-span-2"
            label="End (HH:MM:SS)"
            placeholder="00:00:05"
          />
          <VaInput
            v-model="seg.label"
            class="md:col-span-3"
            label="Word / Stimulus"
            placeholder="e.g. agua, sim"
          />
          <VaSelect
            v-model="seg.modality"
            class="md:col-span-2"
            label="Modality"
            :options="['imagined', 'spoken']"
          />
          <div class="md:col-span-1 flex justify-end">
            <VaButton
              preset="plain"
              color="danger"
              icon="delete"
              aria-label="Remove segment"
              @click="removeSegment(seg)"
            />
          </div>
        </div>
      </VaCardContent>
    </VaCard>

    <VaButton preset="secondary" icon="add" class="w-full" @click="addNewTimeline">
      Add new timeline
    </VaButton>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { TimelineItem } from '../../services/api'

const props = defineProps<{
  modelValue: TimelineItem[]
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: TimelineItem[]): void
}>()

const timelineNames = computed(() => {
  const names = new Set<string>()
  for (const item of props.modelValue) {
    names.add(item.timeline_name || 'Timeline #01')
  }
  return Array.from(names)
})

const segmentsFor = (tlName: string) => {
  return props.modelValue.filter((item) => (item.timeline_name || 'Timeline #01') === tlName)
}

const addSegmentToTimeline = (tlName: string) => {
  const nextIdx = props.modelValue.length + 1
  const pad = String(nextIdx).padStart(2, '0')
  const updated: TimelineItem[] = [
    ...props.modelValue,
    {
      timeline_name: tlName,
      track_type: 'aligned',
      label: '',
      audio_label: `AUDIO ${pad}`,
      eeg_label: `EEG ${pad}`,
      modality: 'imagined',
      start_time: '00:00:00',
      end_time: '00:00:05',
      order: nextIdx,
    },
  ]
  emit('update:modelValue', updated)
}

const addNewTimeline = () => {
  const nextNumber = timelineNames.value.length + 1
  const tlName = `Timeline #${String(nextNumber).padStart(2, '0')}`
  addSegmentToTimeline(tlName)
}

const removeSegment = (target: TimelineItem) => {
  const updated = props.modelValue.filter((item) => item !== target)
  emit('update:modelValue', updated)
}
</script>
