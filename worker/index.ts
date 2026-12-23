/**
 * api.alphacolorlab.com on Cloudflare: every request goes to a single container
 * running `sony-alpha-viet-mcp --http --read-only` (Dockerfile). The server is stateless
 * (stateless_http, read-only data-sample/), so one named instance is enough.
 */
import { DurableObject } from "cloudflare:workers";

interface Env {
  API: DurableObjectNamespace<ApiContainer>;
  LIMIT: RateLimit;
}

const MOST_BYTES = 400_000; // same as BodyLimit in src/sony_alpha_viet/api.py

const later = (status: number, seconds: number, error: string) =>
  Response.json({ error }, { status, headers: { "retry-after": String(seconds), "access-control-allow-origin": "*" } });

const PORT = 8080;
const IDLE_MS = 15 * 60 * 1000; // stop the container after 15 idle minutes
const READY_MS = 60 * 1000; // a cold start (Python imports) must finish within this

export class ApiContainer extends DurableObject<Env> {
  private starting: Promise<void> | null = null;
  private readyImage: string | null = null; // image this object last saw answering

  private ensureRunning(): Promise<void> {
    const c = this.ctx.container!;
    const image = c.images.base;
    if (c.running && !this.starting && this.readyImage === image) return Promise.resolve();
    this.starting ??= (async () => {
      // A deploy leaves the running container alone, and steady traffic would keep the old one alive for good.
      if (c.running && (await this.ctx.storage.get("image")) !== image) await c.destroy();
      if (!c.running) {
        c.start({
          image,
          instance: "basic",
          enableInternet: false, // public mode never fetches URLs (SONY_VN_NO_NET)
          // the container sees Host "container"; let the MCP DNS-rebinding check accept it
          env: { SONY_VN_HOSTS: "container,container:*" },
        });
        c.monitor().catch((e) => console.error("container exited", e));
        await this.ctx.storage.put("image", image); // after start(): if that throws, the next request tries again
      }
      await c.setInactivityTimeout(IDLE_MS);
      const deadline = Date.now() + READY_MS;
      for (;;) {
        try {
          const r = await c.getTcpPort(PORT).fetch("http://container/");
          await r.body?.cancel();
          if (r.status < 500) {
            this.readyImage = image;
            return;
          }
        } catch {
          // not listening yet
        }
        if (Date.now() > deadline) throw new Error("container not ready");
        await scheduler.wait(250);
      }
    })().finally(() => {
      this.starting = null;
    });
    return this.starting;
  }

  async fetch(request: Request): Promise<Response> {
    try {
      await this.ensureRunning();
    } catch (e) {
      console.error(e);
      return later(503, 5, "API đang khởi động, thử lại sau vài giây.");
    }
    const url = new URL(request.url);
    url.protocol = "http:";
    url.host = "container";
    const forwarded = new Request(url, request);
    forwarded.headers.delete("host");
    try {
      return await this.ctx.container!.getTcpPort(PORT).fetch(forwarded);
    } catch (e) {
      // The server ends itself when one call holds it for 30 s (api.py, _alive); the next request starts it again.
      console.error("container stopped answering", e);
      return later(503, 5, "API vừa khởi động lại, thử lại sau vài giây.");
    }
  }
}

export default {
  async fetch(request, env) {
    const bytes = Number(request.headers.get("content-length") ?? 0);
    if (bytes > MOST_BYTES) return later(413, 60, `Tối đa ${MOST_BYTES / 1000} KB mỗi yêu cầu.`);
    // Per caller and per Cloudflare location. A long post costs more than a lookup. ChatGPT, Claude and Gemini call from a few
    // addresses for many people, hence a generous limit (wrangler.jsonc).
    const who = request.headers.get("cf-connecting-ip") ?? "unknown";
    const { success } = await env.LIMIT.limit({ key: who, delta: 1 + Math.floor(bytes / 5_000) }).catch(() => ({ success: true }));
    if (!success) return later(429, 60, "Quá nhiều yêu cầu, thử lại sau một phút.");
    return env.API.getByName("api").fetch(request);
  },
} satisfies ExportedHandler<Env>;
