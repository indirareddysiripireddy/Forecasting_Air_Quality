import { NextRequest, NextResponse } from "next/server";
import { publicEnvironment, PublicAPIError } from "@/lib/public-environment";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60;
async function handle(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> },
) {
  const { path: segments } = await context.params;
  const path = segments.join("/");
  try {
    if (segments.some((s) => s === ".." || s === "." || s.includes("\\")))
      throw new PublicAPIError(400, "INVALID_PATH", "Invalid API path.");
    let bytes = new Uint8Array();
    if (request.body) {
      const reader = request.body.getReader(),
        chunks: Uint8Array[] = [];
      let length = 0;
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        length += value.length;
        if (length > 65536) {
          await reader.cancel();
          throw new PublicAPIError(
            413,
            "REQUEST_TOO_LARGE",
            "Request body exceeds the allowed size.",
          );
        }
        chunks.push(value);
      }
      bytes = new Uint8Array(length);
      let offset = 0;
      for (const chunk of chunks) {
        bytes.set(chunk, offset);
        offset += chunk.length;
      }
    }
    const configured =
      process.env.BACKEND_API_URL ||
      (!process.env.VERCEL ? "http://127.0.0.1:8000" : null);
    const point =
      request.nextUrl.searchParams.get("location_id")?.startsWith("point:") ||
      segments.some((s) => s.startsWith("point:"));
    const publishedResearch =
      process.env.BACKEND_PUBLISHED_RESEARCH === "1" &&
      request.method === "GET" &&
      (path === "models" ||
        path === "models/metrics" ||
        /^models\/.+\/(predictions|explanations)$/.test(path) ||
        path === "forecast/model");
    if (
      configured &&
      path !== "locations/current" &&
      !point &&
      !publishedResearch
    ) {
      const base = new URL(configured);
      if (
        !["https:", "http:"].includes(base.protocol) ||
        base.username ||
        base.password ||
        base.pathname !== "/" ||
        base.search ||
        base.hash
      )
        throw new PublicAPIError(
          503,
          "BACKEND_CONFIGURATION_ERROR",
          "The backend origin is not configured correctly.",
        );
      const headers = new Headers();
      for (const name of [
        "authorization",
        "content-type",
        "cookie",
        "origin",
        "x-csrf-protection",
        "idempotency-key",
      ]) {
        const v = request.headers.get(name);
        if (v) headers.set(name, v);
      }
      const upstream = await fetch(
        `${base.origin}/api/v1/${segments.map(encodeURIComponent).join("/")}${request.nextUrl.search}`,
        {
          method: request.method,
          headers,
          body: bytes.length ? Buffer.from(bytes) : undefined,
          cache: "no-store",
          redirect: "manual",
          signal: AbortSignal.timeout(25000),
        },
      );
      const out = new Headers({
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
      });
      for (const name of ["content-type", "retry-after", "x-request-id"]) {
        const v = upstream.headers.get(name);
        if (v) out.set(name, v);
      }
      for (const cookie of upstream.headers.getSetCookie())
        out.append("set-cookie", cookie);
      return new Response(upstream.body, {
        status: upstream.status,
        headers: out,
      });
    }
    let body = {};
    if (bytes.length) {
      try {
        body = JSON.parse(new TextDecoder().decode(bytes));
      } catch {
        throw new PublicAPIError(
          422,
          "INVALID_JSON",
          "Valid JSON is required.",
        );
      }
      if (!body || typeof body !== "object" || Array.isArray(body))
        throw new PublicAPIError(
          422,
          "INVALID_JSON",
          "A JSON object is required.",
        );
    }
    const result = await publicEnvironment(
      path,
      request.method,
      request.nextUrl.searchParams,
      body,
    );
    return NextResponse.json(result, {
      headers: {
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
      },
    });
  } catch (e) {
    const err =
      e instanceof PublicAPIError
        ? e
        : new PublicAPIError(
            502,
            "BACKEND_UNAVAILABLE",
            "The API service is unavailable. Please retry; no replacement data is supplied.",
          );
    return NextResponse.json(
      {
        error: { code: err.code, message: err.message, details: [] },
        request_id: crypto.randomUUID(),
      },
      {
        status: err.status,
        headers: {
          "Cache-Control": "no-store",
          "X-Content-Type-Options": "nosniff",
          ...(err.retryAfter ? { "Retry-After": String(err.retryAfter) } : {}),
        },
      },
    );
  }
}
export { handle as GET, handle as POST, handle as PATCH, handle as DELETE };
