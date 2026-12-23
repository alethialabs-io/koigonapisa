// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { fetchSameHost, internalAddress, publicUrl, readCapped } from "@/lib/safe-fetch";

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
