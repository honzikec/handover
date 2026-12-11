# Share Handover between computers

Use one copy of Handover on a server you control. Both browsers open the same HTTPS address. Each saves notes locally first, then exchanges changes with the server when connected. A draft stays on the device where you typed it.

## Run the server

Unzip `Handover.zip` on your server or copy `server.py`, `public/`, `Dockerfile`, `.dockerignore` and `compose.yaml` to a directory there. In that directory, generate a random key once and start the container.

```sh
(set -C; umask 077; printf 'HANDOVER_KEY=%s\n' "$(openssl rand -hex 32)" > .env)
docker compose up -d --build
curl -fsS http://127.0.0.1:8765/api/status
```

The status should be `{"sync": true}`. Use `docker-compose` if that's the command installed on your server. Keep the key from `.env` in your password manager and keep that file out of version control. The named volume `handover-data` holds the database across container updates.

### Without Docker

Run `python3 server.py` with Python 3.9 or later. Set `HANDOVER_KEY` in the process environment to enable sync. The Python script doesn't read `.env`. Use a service manager to restart it on boot.

| Environment variable | Default for the Python script |
| --- | --- |
| `HANDOVER_HOST` | `127.0.0.1` |
| `HANDOVER_PORT` | `8765` |
| `HANDOVER_DB` | `data/handover.sqlite3` beside the script |
| `HANDOVER_KEY` | Empty, which disables sync and leaves notes in each browser |

## Connect both devices

Keep the Python HTTP service on a private interface. Give Handover a dedicated HTTPS hostname and proxy the entire site, including `/api/`, to the service. For example, with Caddy running on the same host, replace the example name in this Caddyfile entry.

```caddyfile
handover.example.com {
    reverse_proxy 127.0.0.1:8765
}
```

Open the HTTPS address on both machines and enter the same key in the app's sync settings. Point the hotkey launcher on each machine to that address too. Save a test note on one device, wait for sync and bring Handover to the foreground on the other.

If you started on localhost, export those notes and import them at the new address. Browser storage is separate for each hostname, port, protocol and profile.

## Data and recovery

- One key grants access to the entire notebook. The browser stores it locally for background sync. The server stores plain text in SQLite. Protect browser profiles, the server and backups accordingly.
- To rotate the key, update the server environment and restart the service. With Compose, edit `.env` and run `docker compose up -d --force-recreate`. Reconnect each device using the new key. This preserves existing notes.
- Deletions sync across devices. The server keeps a record of the deleted ID, device and timestamp with the text removed so a computer coming back online can't accidentally bring the note back.
- For a consistent database backup, stop the service, copy the data directory and start the service again. With Compose, use `docker compose stop handover`, `docker compose cp handover:/data ./handover-backup`, then `docker compose start handover`. Use a fresh destination for each backup. After restoring an older database, reconnect each browser to replay local changes.
