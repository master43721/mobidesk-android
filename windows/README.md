# MobiDesk Windows Desktop Client

Native Windows 10/11 desktop client (`MobiDesk-Windows-x64.exe`) matching the MobiDesk Android R2 visual design and VM-pool protocol.

## Features

- Dark slate (`#0B0F19`) + emerald (`#10B981`) PySide6 (Qt 6) interface with HiDPI scaling
- Supabase Auth email/password sign-in
- Dynamic VM pool claiming (`claim_vm`), 60s heartbeat (`heartbeat_vm`), and automatic overlay reset on disconnect (`release_vm`)
- **LAN Direct → Cloudflare Tunnel** automatic endpoint resolution (`GET {lan_url}/health`, 2s timeout)
- Single-use 60s session grant (`POST {base_url}/v1/session-grants`)
- Local loopback (`127.0.0.1:<free_port>`) single-peer TCP ↔ RFC 6455 binary WebSocket relay (`{ws_base_url}/v1/rdp`)
- Launches built-in Windows `mstsc.exe` with Full Screen or Windowed (1280×720) mode, clipboard & audio redirection, and `username:s:.\demo_student`

## Configuration

No secrets are hardcoded in source. At runtime (or build time via CI-generated `_build_config.py`), set:

- `MOBIDESK_SUPABASE_URL` (fallback: `SUPABASE_URL`)
- `MOBIDESK_SUPABASE_ANON_KEY` (fallback: `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_ANON_KEY`)

## Local Development & Tests

```bash
pip install -r windows/requirements.txt
python windows/generate_icon.py
python -m unittest discover -s windows/tests -v
python windows/main.py
```

## Build Executable (Windows)

Built automatically via `.github/workflows/windows-build.yml` on `windows-latest` and published to GitHub Releases under tag `windows-latest-exe`.
