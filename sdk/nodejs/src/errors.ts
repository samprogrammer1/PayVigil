export class PayMindError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "PayMindError";
  }
}

export class PayMindAPIError extends PayMindError {
  readonly statusCode: number;
  readonly detail: string | null;

  constructor(message: string, statusCode: number, detail: string | null = null) {
    super(message);
    this.name = "PayMindAPIError";
    this.statusCode = statusCode;
    this.detail = detail;
  }
}

export class PayMindConnectionError extends PayMindError {
  constructor(message: string) {
    super(message);
    this.name = "PayMindConnectionError";
  }
}
