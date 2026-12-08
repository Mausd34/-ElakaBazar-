/**
 * Resolve a product image URL to something the browser can load.
 *
 * - null / empty string  -> local placeholder
 * - absolute http(s) URL -> returned as-is (e.g. external catalogue images)
 * - relative path (/media/...) -> resolved against the backend origin
 *   derived from VITE_API_URL (http://127.0.0.1:8000/api/v1 -> http://127.0.0.1:8000)
 *
 * Callers should still attach an onError handler that falls back to the
 * placeholder, in case the resolved URL returns an error (404, etc.).
 */
const RAW_API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api/v1'
const API_ORIGIN = RAW_API_URL.replace(/\/api\/v1\/?$/, '').replace(/\/+$/, '')
const PLACEHOLDER = '/placeholder.svg'

export function getImageUrl(url: string | null | undefined): string {
  if (!url || !url.trim()) return PLACEHOLDER
  const trimmed = url.trim()
  if (trimmed.startsWith('http://') || trimmed.startsWith('https://')) return trimmed
  if (trimmed.startsWith('/')) return `${API_ORIGIN}${trimmed}`
  return `${API_ORIGIN}/${trimmed}`
}

export { PLACEHOLDER }
