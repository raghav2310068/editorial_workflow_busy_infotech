const jsonError = (detail, status) =>
  new Response(JSON.stringify({ detail }), {
    status,
    headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
  });

export async function onRequest(context) {
  const configuredOrigin = context.env.DJANGO_API_ORIGIN;
  if (!configuredOrigin) {
    return jsonError("The Django API origin is not configured.", 503);
  }

  let apiOrigin;
  try {
    apiOrigin = new URL(configuredOrigin);
  } catch {
    return jsonError("The Django API origin is invalid.", 500);
  }
  if (
    (apiOrigin.protocol !== "https:" && apiOrigin.hostname !== "localhost") ||
    apiOrigin.pathname !== "/" ||
    apiOrigin.search ||
    apiOrigin.hash
  ) {
    return jsonError("The Django API origin must be an HTTPS origin.", 500);
  }

  const incoming = new URL(context.request.url);
  const upstreamUrl = new URL(`${incoming.pathname}${incoming.search}`, apiOrigin.origin);
  const headers = new Headers(context.request.headers);
  headers.delete("host");
  headers.set("X-Forwarded-Proto", "https");
  headers.set("Cache-Control", "no-store");

  const method = context.request.method.toUpperCase();
  let upstream;
  try {
    upstream = await fetch(upstreamUrl, {
      method,
      headers,
      body: method === "GET" || method === "HEAD" ? undefined : context.request.body,
      redirect: "manual",
    });
  } catch {
    return jsonError("The Django API could not be reached.", 502);
  }

  const setCookies =
    typeof upstream.headers.getSetCookie === "function"
      ? upstream.headers.getSetCookie()
      : [upstream.headers.get("set-cookie")].filter(Boolean);
  const responseHeaders = new Headers(upstream.headers);
  responseHeaders.delete("set-cookie");
  responseHeaders.delete("content-encoding");
  responseHeaders.delete("content-length");
  responseHeaders.delete("transfer-encoding");
  responseHeaders.set("Cache-Control", "no-store");
  for (const cookie of setCookies) {
    responseHeaders.append("set-cookie", cookie);
  }
  return new Response(upstream.body, {
    status: upstream.status,
    statusText: upstream.statusText,
    headers: responseHeaders,
  });
}
