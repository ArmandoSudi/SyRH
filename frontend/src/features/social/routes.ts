import type { RouteRecordRaw } from 'vue-router'

import { MODULE_PERMISSIONS } from '@/shared/utils/modules'

export const routes: RouteRecordRaw[] = [
  {
    path: 'social',
    name: 'social',
    component: () => import('./views/SocialView.vue'),
    // `?facture=5` opens that invoice.
    props: (route) => ({ facture: Number(route.query.facture) || null }),
    meta: { title: 'Social', permission: MODULE_PERMISSIONS.social },
  },
]
