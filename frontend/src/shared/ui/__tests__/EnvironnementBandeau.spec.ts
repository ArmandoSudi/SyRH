import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

import { request } from '@/shared/utils/http'

import EnvironnementBandeau from '../EnvironnementBandeau.vue'

vi.mock('@/shared/utils/http')

describe('EnvironnementBandeau', () => {
  it.each([
    ['test', true],
    ['formation', true],
    ['production', false],
    ['developpement', false],
  ])('%s', async (environnement, dit) => {
    vi.mocked(request).mockResolvedValue({ environnement })
    const wrapper = mount(EnvironnementBandeau)
    await flushPromises()
    expect(wrapper.find('[data-test=environnement]').exists()).toBe(dit)
  })
})
