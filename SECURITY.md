# Security policy

Scout is a local-first personal tool. It is not designed to be exposed to the
public internet or run as a multi-tenant service.

## Reporting a vulnerability

Please do not open a public issue for a security problem. Use GitHub’s private
vulnerability reporting for `michaelatamuk/scout`, or contact the maintainer
directly. Include a minimal reproduction and the affected version. Do not include
real API keys, CVs, or personal data in the report.

## Design boundaries

- **Local data.** The SQLite database, files, exports, logs, and key live under
  `~/.scout` by default. They are excluded from git.
- **Loopback by default.** The server binds to `127.0.0.1`. Binding to another
  host requires `SCOUT_API_TOKEN` with at least 32 characters, and the API checks
  the token on every non-health request. This is still a personal-tool safeguard,
  not a hardened internet-facing auth system.
- **Secrets at rest.** Model and source credentials are encrypted with a local
  Fernet key (`~/.scout/key`, mode 0600 where supported) or read from
  `SCOUT_*` environment variables. The API returns only a hint and timestamp.
- **No secret logging.** Run traces record tool names, arguments, and results.
  Do not put secrets in prompts or tool arguments. The UI masks stored secrets.
- **Human approval for outbound actions.** Exports, submissions, emails, shares,
  and destructive data operations require a human decision. The approval record
  is bound to a canonical payload hash; a changed payload cannot reuse it. Agent
  actors are refused by the approval service.
- **Evidence before export.** Documents contain claims linked to facts. Numbers
  and named entities are checked. Rejected claims block export until fixed.
- **URL safety.** Server-side fetches reject loopback, private, link-local, and
  cloud metadata addresses after DNS resolution, and respect robots policy.
- **No network by default in tests.** The default test suite uses fakes and a
  temporary home. Live model or network tests are opt-in.

## Threat model

Scout assumes one trusted human on one machine. It does not defend against a
compromised operating system, a malicious local process with file access, or an
attacker who already has the user’s session. It does try to prevent:

- accidental secret commits and secret disclosure through the API/UI;
- prompt-injected job content causing unauthorized outbound actions;
- fabricated experience or metrics reaching an exported document;
- SSRF through source URLs;
- silent auto-apply or mass messaging;
- an agent approving its own work.

## Remote access with Cloudflare Tunnel

Scout is a personal local tool. If you expose it with a Cloudflare quick tunnel:

- Run `scripts/serve-cloud.ps1`. It generates a 20-character password and a
  magic-link token under `~/.scout/cloud-access.txt`, enables HTTP Basic Auth on
  every route, restarts the local server, and starts the tunnel.
- The tunnel URL is public; the password and magic-link token are the only
  things protecting your career data. The token is a bearer credential: anyone
  with the link gets a cookie. Treat it like the password and rotate both if the
  link leaks.
- A quick tunnel is ephemeral: the URL changes when it restarts. For a stable
  hostname, use a named Cloudflare Tunnel and Cloudflare Access (email/SSO)
  instead of relying on Basic Auth alone.
- Do not put the password or tunnel URL in the repository, screenshots, or logs.
- Stop the tunnel when you are done. The local server can keep running on
  loopback.

## Operational guidance

- Keep the server on loopback. If you must use another host, use a long random
  token, a trusted network, and a reverse proxy with TLS.
- Review the agent trace and the exact payload before approving an export or any
  future outbound action.
- Rotate a model or source key immediately if it is exposed. Re-enter it in
  Settings after rotation.
- Back up with `scout backup`, not by copying a live SQLite file.
- Delete `~/.scout` to remove all local Scout data. Treat the directory as
  sensitive: it contains your career history.
