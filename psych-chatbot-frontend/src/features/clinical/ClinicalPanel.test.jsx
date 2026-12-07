import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ClinicalPanel from './ClinicalPanel'
import { apiFetch } from '../../services/api'

vi.mock('../../i18n', () => ({ useI18n: () => ({ t: (key) => key }) }))
vi.mock('../../services/api', () => ({ apiFetch: vi.fn() }))

const ITEM = 'Little interest or pleasure in doing things'

describe('ClinicalPanel', () => {
  beforeEach(() => {
    vi.mocked(apiFetch).mockImplementation((path) => {
      if (path === '/api/v1/clinical/assessments') {
        return Promise.resolve({
          instruments: [
            {
              id: 'phq-9',
              items: [ITEM],
              options: [{ value: 0, label: 'Not at all' }],
            },
          ],
        })
      }
      if (path === '/api/v1/clinical/modules') return Promise.resolve({ modules: [] })
      if (path === '/api/v1/clinical/plan') return Promise.resolve({ plan: null })
      if (path === '/api/v1/clinical/progress') return Promise.resolve({})
      return Promise.resolve({})
    })
  })

  it('renders questionnaire wording served by the backend', async () => {
    render(<ClinicalPanel />)
    expect(await screen.findByText(new RegExp(ITEM))).toBeInTheDocument()
    expect(screen.getByText('Not at all')).toBeInTheDocument()
    expect(apiFetch).toHaveBeenCalledWith('/api/v1/clinical/assessments')
  })
})
