// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { fetchSameHost, internalAddress, ipv6Groups, pinnedRequest, publicTarget, publicUrl, readCapped } from "@/lib/safe-fetch";

describe("internal addresses", () => {
  it("private, loopback, link-local, multicast, mapped and unparseable ones", () => {
    for (const ip of ["0.0.0.0", "10.0.0.1", "100.64.0.1", "127.0.0.1", "169.254.169.254", "172.16.0.1", "172.31.255.255", "192.168.1.1", "224.0.0.1", "255.255.255.255", "::", "::1", "fc00::1", "fd12::1", "fe80::1", "ff02::1", "::ffff:10.0.0.1", "nonsense"]) {
      expect(internalAddress(ip), ip).toBe(true);
    }
  });
  it("public ones", () => {
    for (const ip of ["93.184.216.34", "172.32.0.1", "8.8.8.8", "2a00:1450:4001:80b::200e"]) expect(internalAddress(ip), ip).toBe(false);
  });
});

describe("publicUrl", () => {
  const pub = async () => ["93.184.216.34"];
  it("http(s) on a default port to a public host", async () => {
    expect((await publicUrl("http://ocsp.example.bg/x", pub))?.host).toBe("ocsp.example.bg");
    expect((await publicUrl("https://ocsp.example.bg", pub))?.protocol).toBe("https:");
  });
  it("refuses other schemes, ports, credentials, local names and private answers", async () => {
    for (const u of ["file:///etc/passwd", "ftp://x.bg/", "http://x.bg:8080/", "http://u:p@x.bg/", "http://localhost/", "http://a.internal/", "http://127.0.0.1/", "http://[::1]/", "not a url"]) {
      expect(await publicUrl(u, pub), u).toBeUndefined();
    }
    expect(await publicUrl("http://x.bg/", async () => ["93.184.216.34", "10.0.0.1"])).toBeUndefined();
    expect(await publicUrl("http://x.bg/", async () => [])).toBeUndefined();
    expect(await publicUrl("http://x.bg/", async () => Promise.reject(new Error("NXDOMAIN")))).toBeUndefined();
  });
});

describe("readCapped", () => {
  it("reads up to the cap and refuses more", async () => {
    expect((await readCapped(new Response(new Uint8Array(10)), 10))?.length).toBe(10);
    expect(await readCapped(new Response(new Uint8Array(11)), 10)).toBeUndefined();
    const stream = new ReadableStream({
      pull(c) {
        c.enqueue(new Uint8Array(1024));
      },
    });
    expect(await readCapped(new Response(stream), 4096)).toBeUndefined();
  });
});

describe("fetchSameHost", () => {
  const redirecting = (to: string, calls: string[]) =>
    (async (url: string, init?: RequestInit) => {
      calls.push(url);
      expect(init?.redirect).toBe("manual");
      return calls.length === 1 ? new Response(null, { status: 302, headers: { location: to } }) : new Response("ok");
    }) as unknown as typeof fetch;

  it("follows a redirect on the same host", async () => {
    const calls: string[] = [];
    expect(await (await fetchSameHost("https://bar-register.bg/search", {}, redirecting("/search?x=1", calls))).text()).toBe("ok");
    expect(calls).toEqual(["https://bar-register.bg/search", "https://bar-register.bg/search?x=1"]);
  });

  it("never off the host or to plain http", async () => {
    await expect(fetchSameHost("https://bar-register.bg/search", {}, redirecting("https://169.254.169.254/", []))).rejects.toThrow();
    await expect(fetchSameHost("https://bar-register.bg/search", {}, redirecting("http://bar-register.bg/x", []))).rejects.toThrow();
  });
});

describe("IPv6 forms that carry IPv4", () => {
  it("are decoded or refused", () => {
    expect(ipv6Groups("::ffff:7f00:1")).toEqual([0, 0, 0, 0, 0, 0xffff, 0x7f00, 1]);
    expect(ipv6Groups("::ffff:127.0.0.1")).toEqual([0, 0, 0, 0, 0, 0xffff, 0x7f00, 1]);
    for (const ip of ["::ffff:7f00:1", "::ffff:a00:1", "::7f00:1", "::127.0.0.1", "2002:7f00:1::1", "2002:5db8:d822::1", "2001:0:4136:e378::1", "64:ff9b::808:808", "[::1]", "fe80::1%eth0"]) {
      expect(internalAddress(ip), ip).toBe(true);
    }
    expect(internalAddress("::ffff:5db8:d822")).toBe(false); // mapped 93.184.216.34
  });
});

describe("pinnedRequest: the checked address, not a second DNS answer", () => {
  it("goes to the pinned address whatever the host name, caps the body, follows no redirect", async () => {
    const http = await import("node:http");
    const server = http.createServer((req, res) => {
      if (req.url === "/big") {
        res.end(Buffer.alloc(2048));
        return;
      }
      if (req.url === "/redirect") {
        res.writeHead(302, { location: "http://10.0.0.1/" }).end();
        return;
      }
      res.end(`host=${req.headers.host}`);
    });
    await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
    const port = (server.address() as { port: number }).port;
    try {
      // a name that resolves nowhere: only the pinned address can answer
      const a = await pinnedRequest(new URL(`http://ocsp.pinned.invalid:${port}/`), "127.0.0.1", { method: "GET", headers: {} }, 1024, 5000);
      expect(a.status).toBe(200);
      expect(new TextDecoder().decode(a.body)).toBe(`host=ocsp.pinned.invalid:${port}`);
      expect((await pinnedRequest(new URL(`http://x.invalid:${port}/big`), "127.0.0.1", { method: "GET", headers: {} }, 1024, 5000)).body).toBeUndefined();
      expect((await pinnedRequest(new URL(`http://x.invalid:${port}/redirect`), "127.0.0.1", { method: "GET", headers: {} }, 1024, 5000)).status).toBe(302);
    } finally {
      server.close();
    }
  });

  it("publicTarget returns the address it checked", async () => {
    expect(await publicTarget("http://ocsp.example.bg/", async () => ["93.184.216.34"])).toEqual({ url: new URL("http://ocsp.example.bg/"), address: "93.184.216.34" });
  });
});
