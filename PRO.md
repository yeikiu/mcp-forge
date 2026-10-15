# mcp-forge Pro pack

The free core (`mcp_forge`) is MIT and always will be: runtime, generator,
`basic` template, `doctor`, `StdioClient`. The Pro pack is the part that
takes a working server and makes it something you would point at production
data.

**39 EUR** one developer · **149 EUR** team of up to 10 · 30-day refund.

> Checkout link: *coming online with the store*. Until it is live, open an
> issue titled "Pro pack" or write to the address in the repo profile and you
> get it the same day.

---

## 1. `http-api` template — wrap a REST API as tools

A dependency-free HTTP layer built for tool calls:

* retries with exponential backoff on 408/425/429/5xx and network errors,
  honouring `Retry-After`;
* a token bucket shared by every tool, so parallel calls cannot stampede an
  upstream;
* a TTL response cache — a model asks the same question three times and the
  API sees one request — with hit/miss counters exposed as a tool;
* credentials read from the environment only, never from tool arguments;
* a host guard: a path pointing anywhere but your base URL is refused;
* pagination helper that stops at the first empty page.

**9 tests**, offline, against a local HTTP stub: cache hit, cache bypass,
pagination, a 503 that succeeds on retry, a 404 that becomes a readable tool
error, a blocked cross-host call.

## 2. `sqlite` template — read-only SQL a model can drive

Six layers between the model and your data: read-only connection (`mode=ro`),
one statement per call, keyword allow-list, keyword blocklist (ATTACH,
`load_extension`, `readfile`…), comments stripped before any check, and caps
on rows, cell size and total payload with a `truncated` flag.

Tools: `query` (with `?` parameter binding), `list_tables` with row counts,
`describe_table` with indexes, `explain_guard` to dry-run a statement.

**22 tests**, including the guard-rail battery (DROP, INSERT, stacked
statements, ATTACH, comment smuggling) and proof that the connection itself
rejects writes.

## 3. `scraper` template — read the public web without getting banned

robots.txt parsed and obeyed per host, per-host throttle, TTL page cache,
2 MB response cap, host allow-list, and stdlib HTML parsing: readable text
with scripts and styles stripped, absolute links with regex filtering, and
HTML tables turned into header + rows.

**10 tests** against a site served from a local thread, including a
`Disallow` that results in zero requests reaching the page.

## 4. Conformance suite — 32 checks for any MCP server

Language-agnostic: it launches a command and speaks the protocol.

```bash
MCP_COMMAND="node dist/index.js" pytest conformance/test_conformance.py -q
```

Handshake and version negotiation, serverInfo, capabilities, tool-name and
schema validity, required/typed/unknown arguments, `structuredContent`
validated against the declared `outputSchema`, error codes, malformed JSON,
50 kB arguments, pipelined requests answered in order, stdout purity, and a
clean exit when stdin closes.

## 5. CI workflow

GitHub Actions matrix (Python 3.10-3.12 × Linux/Windows) running your tests,
the doctor and the conformance suite on every push. Copy, set `MCP_COMMAND`,
done.

## 6. Hardening guide

Twelve sections on what actually breaks: stdout discipline, validation,
timeout layering, errors as data, secrets, path sandboxing, read-only
databases, result caps, network politeness, tool naming for a model,
protocol-level testing, and CI — plus a pre-flight checklist.

---

## Licence

Build and sell whatever you like with it, including client work; do not
resell the pack itself. Full text ships with the pack.
