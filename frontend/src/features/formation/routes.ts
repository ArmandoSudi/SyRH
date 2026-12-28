import type { RouteRecordRaw } from 'vue-router'

import { MODULE_PERMISSIONS } from '@/shared/utils/modules'

export const routes: RouteRecordRaw[] = [
  {
    path: 'formation',
    name: 'formation',
    component: () => import('./views/FormationView.vue'),
    // `?session=5` opens that session.
    props: (route) => ({ session: Number(route.query.session) || null }),
    meta: { title: 'Formation', permission: MODULE_PERMISSIONS.formation },
  },
]
