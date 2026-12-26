export type Passkey = {
  id: string;
  name: string;
};

export type Account = {
  id: string;
  email: string;
  is_admin: boolean;
  totp: boolean;
  passkeys: Passkey[];
  recovery_codes_left: number;
};

type ValidationProblem = {
  loc: unknown[];
  msg: string;
};

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

const ACCOUNT_PATH = "/v1/account";

const unauthorizedListeners = new Set<() => void>();

/**
 * Calls the listener whenever a request other than loading the account returns
 * 401, which can mean the session has ended. Returns a function that stops it.
 */
export function onUnauthorized(listener: () => void): () => void {
  unauthorizedListeners.add(listener);

  return () => {
    unauthorizedListeners.delete(listener);
  };
}

async function readErrorMessage(response: Response): Promise<string> {
  const fallbackMessage = `The request failed with status ${response.status}.`;
  let responseBody: { detail?: string | ValidationProblem[] } | null;

  try {
    responseBody = await response.json();
  } catch {
    return fallbackMessage;
  }

  const detail = responseBody?.detail;

  if (typeof detail === "string") {
    return detail;
  }

  if (Array.isArray(detail)) {
    const messages = detail.map((problem) => problem.msg);
    return messages.join(" ");
  }

  return fallbackMessage;
}

/**
 * Sends a same-origin request, so the browser adds the session cookie. Returns
 * undefined for a 204 and throws an ApiError for any status that is not OK.
 */
export async function apiRequest<ResponseBody>(
  method: string,
  path: string,
  body?: unknown,
): Promise<ResponseBody> {
  const headers: Record<string, string> = {};
  let requestBody: BodyInit | undefined;

  // The browser sets the multipart content type, with its boundary, for FormData.
  if (body instanceof FormData) {
    requestBody = body;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    requestBody = JSON.stringify(body);
  }

  const response = await fetch(path, {
    method,
    headers,
    body: requestBody,
    credentials: "same-origin",
  });

  if (!response.ok) {
    const message = await readErrorMessage(response);

    if (response.status === 401 && path !== ACCOUNT_PATH) {
      for (const listener of unauthorizedListeners) {
        listener();
      }
    }

    throw new ApiError(response.status, message);
  }

  if (response.status === 204) {
    return undefined as ResponseBody;
  }

  return (await response.json()) as ResponseBody;
}
