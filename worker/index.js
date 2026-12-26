// javis.no – serverer den statiske siden og teller sidevisninger (AB i bunnmenyen).
// Kun ett tall lagres. Ingen informasjonskapsler, IP-adresser eller andre opplysninger om leserne.
import { DurableObject } from "cloudflare:workers";

export class Teller extends DurableObject {
  async lesAntall() {
    return (await this.ctx.storage.get("antall")) || 0;
  }
  async tell() {
    const antall = (await this.lesAntall()) + 1;
    await this.ctx.storage.put("antall", antall);
    return antall;
  }
}

const ROBOT = /bot|crawl|spider|slurp|headless|lighthouse|preview/i;

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname !== "/api/visninger") return env.ASSETS.fetch(request);
    if (request.method !== "GET" && request.method !== "POST") {
      return new Response(null, { status: 405, headers: { Allow: "GET, POST" } });
    }
    const hode = { "Cache-Control": "no-store" };
    try {
      const teller = env.TELLER.get(env.TELLER.idFromName("javis.no"));
      const skalTelles =
        request.method === "POST" &&
        request.headers.get("Origin") === url.origin &&
        !ROBOT.test(request.headers.get("User-Agent") || "");
      const antall = skalTelles ? await teller.tell() : await teller.lesAntall();
      return Response.json({ antall }, { headers: hode });
    } catch (e) {
      return Response.json({ feil: "Telleren er ikke tilgjengelig" }, { status: 503, headers: hode });
    }
  },
};
