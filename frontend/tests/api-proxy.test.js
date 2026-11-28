import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const proxyUrl = pathToFileURL(resolve("functions/api/[[path]].js")).href;
const { onRequest } = await import(proxyUrl);
const originalFetch = globalThis.fetch;

afterEach(() => {
  globalThis.fetch = originalFetch;
});

test("proxies API requests and preserves session, CSRF, and multiple cookies", async () => {
  let upstreamRequest;
  globalThis.fetch = async (url, options) => {
    upstreamRequest = { url: String(url), options };
    const headers = new Headers();
    headers.append("Set-Cookie", "sessionid=abc; Path=/; Secure; HttpOnly");
    headers.append("Set-Cookie", "csrftoken=xyz; Path=/; Secure");
    return new Response('{"ok":true}', { status: 200, headers });
  };

  const request = new Request("https://project.pages.dev/api/auth/login/?next=%2F", {
    method: "POST",
    headers: {
      Cookie: "csrftoken=xyz",
      Origin: "https://project.pages.dev",
      "X-CSRFToken": "xyz",
      "Content-Type": "application/json",
    },
    body: '{"email":"editor@example.com"}',
  });
  const response = await onRequest({
    request,
    env: { DJANGO_API_ORIGIN: "https://api.example.com" },
  });

  assert.equal(response.status, 200);
  assert.equal(upstreamRequest.url, "https://api.example.com/api/auth/login/?next=%2F");
  assert.equal(upstreamRequest.options.method, "POST");
  assert.equal(upstreamRequest.options.headers.get("cookie"), "csrftoken=xyz");
  assert.equal(upstreamRequest.options.headers.get("x-csrftoken"), "xyz");
  assert.deepEqual(response.headers.getSetCookie(), [
    "sessionid=abc; Path=/; Secure; HttpOnly",
    "csrftoken=xyz; Path=/; Secure",
  ]);
  assert.equal(response.headers.get("cache-control"), "no-store");
});

test("returns a clear error if the API origin is missing or invalid", async () => {
  const request = new Request("https://project.pages.dev/api/auth/me/");
  const missing = await onRequest({ request, env: {} });
  const invalid = await onRequest({ request, env: { DJANGO_API_ORIGIN: "http://api.example.com" } });

  assert.equal(missing.status, 503);
  assert.match((await missing.json()).detail, /not configured/);
  assert.equal(invalid.status, 500);
  assert.match((await invalid.json()).detail, /HTTPS origin/);
});

test("returns a gateway error when the API cannot be reached", async () => {
  globalThis.fetch = async () => {
    throw new Error("unavailable");
  };
  const request = new Request("https://project.pages.dev/api/auth/me/");
  const response = await onRequest({
    request,
    env: { DJANGO_API_ORIGIN: "https://api.example.com" },
  });

  assert.equal(response.status, 502);
  assert.match((await response.json()).detail, /could not be reached/);
});
