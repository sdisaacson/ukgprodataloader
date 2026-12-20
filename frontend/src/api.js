// Single API access point: injects the Clerk session token (via the AuthBridge
// in main.jsx), parses JSON, and turns 4xx {"error": reason} into thrown
// Errors the pages render inline.

let tokenGetter = null;

export function setTokenGetter(fn) {
  tokenGetter = fn;
}

export async function apiFetch(path, { method = "GET", body } = {}) {
  const options = { method, headers: {} };
  if (tokenGetter) {
    const token = await tokenGetter();
    if (token) options.headers.Authorization = `Bearer ${token}`;
  }
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options);
  if (response.status === 401) throw new UnauthorizedError();
  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }
  if (!response.ok) {
    throw new ApiError(payload?.error || `request failed (${response.status})`, response.status);
  }
  return payload;
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

export class UnauthorizedError extends ApiError {
  constructor() {
    super("session expired", 401);
  }
}

// Like apiFetch but returns the raw Response (for binary downloads).
export async function apiFetchRaw(path) {
  const options = { headers: {} };
  if (tokenGetter) {
    const token = await tokenGetter();
    if (token) options.headers.Authorization = `Bearer ${token}`;
  }
  return fetch(path, options);
}
