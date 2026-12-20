// Single API access point: injects the Clerk session token, parses JSON,
// and turns 4xx {"error": reason} bodies into thrown Errors the pages render.
export async function apiFetch(path, { method = "GET", body } = {}) {
  const options = { method, headers: {} };
  if (window.Clerk) {
    const token = await window.Clerk.session?.getToken?.();
    if (token) options.headers.Authorization = `Bearer ${token}`;
  }
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options);
  if (response.status === 401) {
    throw new UnauthorizedError();
  }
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
