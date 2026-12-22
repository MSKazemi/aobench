# Security Policy

## Supported versions

| Version | Security support |
| --- | --- |
| `v0.4.1` | Supported |
| `v0.4.0` | Update to `v0.4.1` |

The `main` branch is under active development and may differ from either release.

## Scope and exposed services

AOBench evaluates agents against mock HPC environment snapshots. It does not connect to
real clusters, schedulers, or infrastructure.

- **REST API:** `aobench serve rest` starts an HTTP server bound to `127.0.0.1:8000` by
  default; the host and port can be changed. `/health` is public. The `/v1/` routes use
  an `X-API-Key` header when `AOBENCH_API_KEYS` is configured. If that variable is unset,
  the REST API runs in open development mode: requests are accepted without a key and
  receive the `admin` role.
- **MCP server:** `aobench serve mcp` runs over local stdio. Its CLI command does not
  start a network listener or require an API key. The FastMCP server can be configured
  with a JWT verifier for an HTTP transport using `AOBENCH_MCP_JWKS_URI`,
  `AOBENCH_MCP_ISSUER`, and `AOBENCH_MCP_AUDIENCE`; this is separate from REST API-key
  authentication.
- **Leaderboard API:** `aobench.leaderboard.api` is an optional FastAPI app that you run
  yourself with `uvicorn`. Its `/admin/` routes (`rebuild`, `verify`, `supersede`) use HTTP
  Basic authentication with username `admin` and the password in
  `LEADERBOARD_ADMIN_PASSWORD`; if the password is unset or empty, they reject every
  request. The other routes, including `POST /submit` and `POST /submissions`, require no
  authentication.

These servers are intended for local or trusted use. Do not expose them to untrusted
networks.

## Report a vulnerability

Please report suspected vulnerabilities privately through
[GitHub's vulnerability reporting form](https://github.com/MSKazemi/aobench/security/advisories/new).
Include the affected version, the relevant service or command, and steps to reproduce
when possible. Do not disclose a suspected vulnerability in a public issue or discussion
before it has been reviewed.
