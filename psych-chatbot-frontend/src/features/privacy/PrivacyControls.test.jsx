import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import PrivacyControls from './PrivacyControls'
import { apiFetch } from '../../services/api'
import { supabase } from '../../services/supabaseClient'

vi.mock('../../i18n', () => ({ useI18n: () => ({ t: (key) => key }) }))
vi.mock('../../services/api', () => ({ apiFetch: vi.fn() }))
vi.mock('../../services/supabaseClient', () => ({
  supabase: { auth: { signOut: vi.fn() } },
}))

describe('PrivacyControls', () => {
  afterEach(() => cleanup())
  beforeEach(() => {
    vi.stubGlobal('URL', {
      ...URL,
      createObjectURL: vi.fn(() => 'blob:test'),
      revokeObjectURL: vi.fn(),
    })
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
  })

  it('downloads an account export', async () => {
    vi.mocked(apiFetch).mockResolvedValue({ user_id: 'u1', chat_history: [] })
    render(<PrivacyControls />)

    fireEvent.click(screen.getByText('privacy.export'))

    await waitFor(() =>
      expect(apiFetch).toHaveBeenCalledWith('/api/v1/account/export'),
    )
    expect(HTMLAnchorElement.prototype.click).toHaveBeenCalled()
    expect(await screen.findByText('privacy.exported')).toBeInTheDocument()
  })

  it('requires an explicit DELETE confirmation before deleting the account', async () => {
    vi.mocked(apiFetch).mockResolvedValue({ status: 'deleted' })
    vi.mocked(supabase.auth.signOut).mockResolvedValue({})
    render(<PrivacyControls />)

    fireEvent.click(screen.getByRole('button', { name: /^privacy\.delete$/ }))
    const confirm = screen.getByLabelText('privacy.deletePrompt')
    const button = screen.getByRole('button', { name: /^privacy\.deleteButton$/ })
    expect(button).toBeDisabled()

    fireEvent.change(confirm, { target: { value: 'DELETE' } })
    expect(button).toBeEnabled()
    fireEvent.click(button)

    await waitFor(() =>
      expect(apiFetch).toHaveBeenCalledWith('/api/v1/account', { method: 'DELETE' }),
    )
    expect(supabase.auth.signOut).toHaveBeenCalled()
  })
})
