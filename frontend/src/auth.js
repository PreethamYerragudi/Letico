export async function requestApi(path, options = {}) {
  const { query, ...fetchOptions } = options
  const suffix = query ? `?${new URLSearchParams(query)}` : ''
  let response
  try {
    response = await fetch(`/api/${path}/${suffix}`, { credentials: 'same-origin', ...fetchOptions })
  } catch {
    throw new Error('Unable to connect. Please check your connection and try again.')
  }
  const data = await response.json().catch(() => null)
  if (!response.ok || !data) {
    const error = new Error(data?.error || (response.status === 403
      ? 'Your session could not be verified. Please try again.'
      : 'Unable to connect to the service. Please try again.'))
    error.status = response.status
    throw error
  }
  return data
}

export function getSession(options) {
  return requestApi('auth/session', options)
}

export function submitAuth(action, values = {}) {
  return submitApi(`auth/${action}`, values)
}

export async function submitApi(path, values = {}) {
  // Fetch a fresh token because Django rotates it when an account signs in.
  const { csrfToken } = await getSession()
  return requestApi(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
    body: JSON.stringify(values),
  })
}
