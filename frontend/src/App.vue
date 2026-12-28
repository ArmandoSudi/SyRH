<script setup lang="ts">
import { RouterView } from 'vue-router'
import Toast from 'primevue/toast'

import EnvironnementBandeau from '@/shared/ui/EnvironnementBandeau.vue'
</script>

<template>
  <EnvironnementBandeau />
  <RouterView />
  <Toast position="bottom-right" />
</template>
