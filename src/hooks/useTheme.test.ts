import { renderHook, act } from '@testing-library/react'
import { useTheme } from './useTheme'

beforeEach(() => {
  localStorage.clear()
  document.documentElement.removeAttribute('data-theme')
})

test('defaults to dark when no localStorage value', () => {
  const { result } = renderHook(() => useTheme())
  expect(result.current[0]).toBe('dark')
  expect(document.documentElement.getAttribute('data-theme')).toBeNull()
})

test('reads light from localStorage on init', () => {
  localStorage.setItem('cc-theme', 'light')
  const { result } = renderHook(() => useTheme())
  expect(result.current[0]).toBe('light')
  expect(document.documentElement.getAttribute('data-theme')).toBe('light')
})

test('toggle switches dark to light and writes localStorage', () => {
  const { result } = renderHook(() => useTheme())
  act(() => result.current[1]())
  expect(result.current[0]).toBe('light')
  expect(localStorage.getItem('cc-theme')).toBe('light')
  expect(document.documentElement.getAttribute('data-theme')).toBe('light')
})

test('toggle switches light back to dark and removes attribute', () => {
  localStorage.setItem('cc-theme', 'light')
  const { result } = renderHook(() => useTheme())
  act(() => result.current[1]())
  expect(result.current[0]).toBe('dark')
  expect(localStorage.getItem('cc-theme')).toBe('dark')
  expect(document.documentElement.getAttribute('data-theme')).toBeNull()
})
