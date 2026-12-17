# Security Checklist

Check the diff against every item below, and report each hit as a reviewer finding like any other.

- Untrusted input (user text, files, network data, URLs, environment variables) reaching a shell, file path, query,
  `eval`, template, or HTML without checks.
- Any secrets or tokens logged, printed, committed, or sent.
- Loosened auth, permissions, TLS, CORS, sandbox, or Claude settings.
- CI changes: actions not pinned to a commit SHA, `permissions` wider than `contents: read`, `pull_request_target`, or
  secrets reachable from branches other than `main`.
- New dependencies and install scripts, and dependencies that are unmaintained or broader than the card needs.
- Anything that lets content from the VM reach the desktop.
