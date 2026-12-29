# Benefits Manager frontend

Preserved and adapted from [Shadcn Fintech](https://github.com/abderrahimghazali/shadcn-fintech).
The original MIT license is retained in `LICENSE`; upstream commit and file
hashes are recorded in `upstream-source.json`. All upstream pages and components
remain available for future expansion.

The `/benefits` pages connect to the Python benefits manager in the parent
directory through a local API bridge. Start `python3 server.py` there on port
8765, then start this frontend and open `http://127.0.0.1:3001/benefits`.
The preserved template pages show fictional preview data and simulated interactions. Credential inputs are disabled and
payment-number generation is replaced with non-payment placeholders.

## Development

```sh
pnpm install --frozen-lockfile --ignore-scripts
NEXT_TELEMETRY_DISABLED=1 pnpm dev
```

The preview binds to loopback. Keep provider credentials in the Python backend;
never add them here or expose them through `NEXT_PUBLIC_` variables.

## Verification

`pnpm test` uses the ignored local suite in `.local/tests/`. It is only
available in this workspace, not in a fresh clone. The other checks use
tracked project files.

```sh
pnpm test
pnpm exec tsc --noEmit
pnpm peers check
pnpm audit
NEXT_TELEMETRY_DISABLED=1 pnpm build
```

Webpack is selected because the current environment restricts the internal
worker port used by Turbopack. Lifecycle scripts stay disabled in `.npmrc`.
Security findings and review limits are recorded in `security-review.json`.

The template-required stylesheet from `shadcn@4.2.0` is vendored at
`src/app/shadcn.css`, with its license in `LICENSE-shadcn`. This preserves the
component state variants and animations without installing the scaffolding CLI.
