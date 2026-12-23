import type { RouteRecordRaw } from 'vue-router'

import { MODULE_PERMISSIONS } from '@/shared/utils/modules'

export const routes: RouteRecordRaw[] = [
  {
    path: 'social',
    name: 'social',
    component: () => import('./views/SocialView.vue'),
    meta: { title: 'Social', permission: MODULE_PERMISSIONS.social },
  },
]
