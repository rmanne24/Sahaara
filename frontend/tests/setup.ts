import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

afterEach(() => {
  cleanup()
  localStorage.clear()
})

Object.defineProperty(window, 'matchMedia', {
  writable: true,
  value: vi.fn().mockImplementation((query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  })),
})

window.scrollTo = vi.fn()

class MockMediaRecorder {
  static isTypeSupported = () => true
  state = 'inactive'
  ondataavailable: ((event: unknown) => void) | null = null
  onstop: (() => void) | null = null
  start = vi.fn()
  stop = vi.fn()
  addEventListener = vi.fn()
}

// @ts-expect-error test shim
window.MediaRecorder = MockMediaRecorder
