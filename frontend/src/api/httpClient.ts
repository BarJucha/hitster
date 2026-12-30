/**
 * Typed HTTP client wrapper converting FastAPI JSON errors into `ApiClientError`.
 */

export class ApiClientError extends Error {
  public readonly statusCode: number;

  public constructor(message: string, statusCode: number) {
    super(message);
    this.name = "ApiClientError";
    this.statusCode = statusCode;
  }
}

export class HttpClient {
  private readonly baseUrl: string;

  public constructor(baseUrl = "/api") {
    this.baseUrl = baseUrl;
  }

  public async get<T>(path: string): Promise<T> {
    return this.request<T>("GET", path);
  }

  public async post<T>(path: string, body?: unknown): Promise<T> {
    return this.request<T>("POST", path, body);
  }

  public async put<T>(path: string, body?: unknown): Promise<T> {
    return this.request<T>("PUT", path, body);
  }

  public async delete<T>(path: string): Promise<T> {
    return this.request<T>("DELETE", path);
  }

  private async request<T>(method: string, path: string, body?: unknown): Promise<T> {
    const headers: Record<string, string> = {
      Accept: "application/json",
    };
    if (body !== undefined) {
      headers["Content-Type"] = "application/json";
    }

    const response = await fetch(`${this.baseUrl}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      credentials: "same-origin",
    });

    if (!response.ok) {
      let detail = `Błąd zapytania HTTP ${response.status}`;
      try {
        const errPayload = (await response.json()) as { detail?: unknown };
        if (typeof errPayload.detail === "string") {
          detail = errPayload.detail;
        }
      } catch {
        // Fallback to HTTP status description
      }
      throw new ApiClientError(detail, response.status);
    }

    if (response.status === 204) {
      return undefined as T;
    }

    return (await response.json()) as T;
  }
}
