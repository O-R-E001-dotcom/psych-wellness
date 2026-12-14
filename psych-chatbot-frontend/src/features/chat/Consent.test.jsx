import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { Provider } from 'react-redux'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import ChatInterface from './ChatInterface'
import { apiFetch } from '../../services/api'
import { store } from '../../store/store'

vi.mock('../../i18n', () => ({
  useI18n: () => ({ t: (key) => key, locale: 'en-NG', speechLang: 'en-NG' }),
}))
vi.mock('../../services/api', () => ({ apiFetch: vi.fn() }))

describe('chat consent', () => {
  afterEach(() => cleanup())
  beforeEach(() => {
    localStorage.clear()
    vi.mocked(apiFetch).mockResolvedValue({ status: 'recorded' })
  })

  it('records consent server-side before unlocking chat', async () => {
    render(
      <Provider store={store}>
        <ChatInterface userId="user-1" />
      </Provider>,
    )

    fireEvent.click(screen.getByText('chat.accept'))

    await waitFor(() =>
      expect(apiFetch).toHaveBeenCalledWith('/api/v1/consent', {
        method: 'POST',
        body: JSON.stringify({ version: '2026-02', method: 'web' }),
      }),
    )
    expect(
      await screen.findByPlaceholderText('chat.placeholder'),
    ).toBeInTheDocument()
    expect(localStorage.getItem('soulsync_consent_user-1')).toBe('true')
  })

  it('keeps the prompt when consent cannot be recorded', async () => {
    vi.mocked(apiFetch).mockRejectedValue(new Error('offline'))
    render(
      <Provider store={store}>
        <ChatInterface userId="user-2" />
      </Provider>,
    )

    fireEvent.click(screen.getByText('chat.accept'))

    expect(await screen.findByRole('alert')).toHaveTextContent('offline')
    expect(localStorage.getItem('soulsync_consent_user-2')).toBeNull()
  })
})
