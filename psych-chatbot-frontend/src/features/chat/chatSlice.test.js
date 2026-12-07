import { describe, expect, it } from 'vitest'
import reducer, {
  addLocalMessage,
  clearChat,
  postMessage,
  streamResources,
} from './chatSlice'

const initial = reducer(undefined, { type: '@@init' })

describe('chatSlice', () => {
  it('appends the AI reply, emotion and emergency resources', () => {
    let state = reducer(initial, addLocalMessage('I feel low'))
    state = reducer(
      state,
      postMessage.fulfilled(
        {
          reply: 'I hear you.',
          emotion: 'sadness',
          is_emergency: true,
          resources: [{ name: 'MANI', number: '08091116264' }],
        },
        'req',
        { message: 'I feel low' },
      ),
    )

    expect(state.history).toHaveLength(2)
    expect(state.history[1].text).toBe('I hear you.')
    expect(state.currentEmotion).toBe('sadness')
    expect(state.isEmergency).toBe(true)
    expect(state.emergencyResources[0].number).toBe('08091116264')
  })

  it('stores streaming crisis resources', () => {
    const state = reducer(
      initial,
      streamResources({ reply: 'Please call for help', resources: [{ number: '112' }] }),
    )
    expect(state.isEmergency).toBe(true)
    expect(state.emergencyResources[0].number).toBe('112')
  })

  it('clearChat resets all state', () => {
    const dirty = reducer(
      initial,
      { type: postMessage.rejected.type, payload: 'offline' },
    )
    expect(dirty.error).toBe('offline')
    const clean = reducer(dirty, clearChat())
    expect(clean).toEqual(initial)
  })
})
