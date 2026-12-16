<template>
  <div class="inline-flex items-center gap-2 select-none" :style="{ height: `${Math.max(height, 24)}px` }">
    <svg
      :height="Math.max(height, 24)"
      :width="Math.max(height, 24)"
      viewBox="0 0 36 36"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-label="unespVoice logo"
    >
      <rect x="2" y="13" width="3.5" height="10" rx="1.75" :fill="colorsComputed.end" />
      <rect x="8.5" y="7" width="3.5" height="22" rx="1.75" :fill="colorsComputed.end" />
      <rect x="15" y="3" width="3.5" height="30" rx="1.75" :fill="colorsComputed.start" />
      <rect x="21.5" y="9" width="3.5" height="18" rx="1.75" :fill="colorsComputed.start" />
      <rect x="28" y="13" width="3.5" height="10" rx="1.75" :fill="colorsComputed.start" />
    </svg>
    <span
      class="font-bold tracking-tight"
      :style="{
        fontSize: `${Math.round(Math.max(height, 20) * 0.9)}px`,
        color: colorsComputed.start,
        lineHeight: 1,
      }"
    >
      unespVoice
    </span>
  </div>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useColors } from 'vuestic-ui'

const { getColor } = useColors()

const props = withDefaults(
  defineProps<{
    height?: number
    start?: string
    end?: string
  }>(),
  {
    height: 24,
    start: 'primary',
    end: undefined,
  },
)

const colorsComputed = computed(() => {
  return {
    start: getColor(props.start),
    end: getColor(props.end || props.start),
  }
})
</script>
