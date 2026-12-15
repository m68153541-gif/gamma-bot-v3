"""proxy.py — reverse-proxy к Telegram Bot API для бота A-Gamma."""

import os

from aiohttp import ClientSession, ClientTimeout, web

UPSTREAM = "https://api.telegram.org"
HOP = {
    "host", "content-length", "connection", "keep-alive",
    "proxy-authenticate", "proxy-authorization", "te", "trailers",
    "transfer-encoding", "upgrade",
}


async def health(request):
    return web.Response(text="ok")


async def handle(request):
    url = UPSTREAM + request.path_qs
    headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP}
    headers["Host"] = "api.telegram.org"
    body = await request.read()
    timeout = ClientTimeout(total=None, connect=20, sock_read=300)
    async with ClientSession(timeout=timeout) as session:
        async with session.request(
            request.method, url, data=body if body else None, headers=headers
        ) as resp:
            data = await resp.read()
            out = {k: v for k, v in resp.headers.items() if k.lower() not in HOP}
            return web.Response(status=resp.status, body=data, headers=out)


app = web.Application(client_max_size=100 * 1024 * 1024)
app.router.add_get("/healthz", health)
app.router.add_route("*", "/{tail:.*}", handle)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    web.run_app(app, host="0.0.0.0", port=port)
