import { beforeEach, describe, expect, it, vi } from 'vitest'
import { apiFetch } from './api'
import { supabase } from './supabaseClient'

vi.mock('./supabaseClient', () => ({
  supabase: { auth: { getSession: vi.fn() } },
}))

describe('apiFetch', () => {
  beforeEach(() => {
    supabase.auth.getSession.mockResolvedValue({
      data: { session: { access_token: 'test-token' } },
    })
    vi.stubGlobal('fetch', vi.fn())
  })

  it('adds the bearer token and returns the JSON payload', async () => {
    vi.mocked(fetch).mockResolvedValue({
      ok: true,
      json: async () => ({ status: 'ok' }),
    })

    await expect(apiFetch('/health')).resolves.toEqual({ status: 'ok' })
    expect(fetch).toHaveBeenCalledWith(
      'https://api.example.test/health',
      expect.objectContaining({
        headers: expect.objectContaining({ Authorization: 'Bearer test-token' }),
      }),
    )
  })

  it('surfaces the server error detail', async () => {
    vi.mocked(fetch).mockResolvedValue({
      ok: false,
      status: 429,
      json: async () => ({ detail: 'Too many requests' }),
    })

    await expect(apiFetch('/chat')).rejects.toThrow('Too many requests')
  })

  it('fails closed when there is no session', async () => {
    supabase.auth.getSession.mockResolvedValue({ data: { session: null } })
    await expect(apiFetch('/health')).rejects.toThrow('Not authenticated')
    expect(fetch).not.toHaveBeenCalled()
  })
})
