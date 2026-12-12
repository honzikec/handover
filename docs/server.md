# Sync your own devices

Each Handover instance has one notebook. Anyone with its sync key can read, add and delete notes. Use separate deployments, volumes, hostnames and keys for different people. To try it without a server account or any sync setup, [run locally](../README.md#try-it-on-one-computer).

## 1. Start Handover

Use a machine on your private network with Docker Engine, Docker Compose v2 or later, OpenSSL and curl. Work from the repository root or the extracted source ZIP. Keep the complete folder if you plan to add [iPhone recording](../ios/README.md). The commands here use a POSIX shell.

Create a new key once, in a fresh directory. If you already have a `.env` file, preserve it and add a unique `HANDOVER_KEY` entry if missing.

```sh
(umask 077; set -C; key=$(openssl rand -hex 32) && printf 'HANDOVER_KEY=%s\n' "$key" > .env)
docker compose up -d --build
docker compose ps
curl -fsS http://127.0.0.1:8765/api/status
```

Expect `{"sync": true}`. If the service is still starting, try the last command again. The default Compose file binds only to this machine's loopback interface. Keep the value after `HANDOVER_KEY=` in your password manager. Never share the contents of `.env` or the resolved output of `docker compose config`.

### Python alternative for text notes

Run `python3 server.py` with Python 3.9 or later. Set `HANDOVER_KEY` in the process environment to a long, random key before starting. Use the same key after restarts. The script does not read `.env`. Keep the process running using your service manager.

| Variable | Default when running the script |
| --- | --- |
| `HANDOVER_HOST` | `127.0.0.1` |
| `HANDOVER_PORT` | `8765` |
| `HANDOVER_DB` | `data/handover.sqlite3` beside the script |
| `HANDOVER_KEY` | Empty, which disables sync |

## 2. Make the site reachable privately

1. Choose a dedicated hostname, such as `handover.example`, and replace it in every example with your own. Create a DNS entry on your network pointing to the server's LAN address. Check that the **phone and both computers** use DNS that can resolve it.
2. Serve Handover at the root of that hostname on HTTPS port 443. Restrict access to your private network using your firewall or proxy. Keep the backend port private. The Mac app and iPhone shortcuts expect an HTTPS hostname without a port or path prefix.
3. Use a certificate trusted by every device. If your organization manages certificates, use its approved configuration. For a private installation with Caddy running directly on the same host, this is a minimal [local HTTPS](https://caddyserver.com/docs/automatic-https#local-https) example.

```caddyfile
handover.example {
    tls internal
    reverse_proxy 127.0.0.1:8765
}
```

With `tls internal`, each client must trust the public root certificate of your Caddy certificate authority. Verify the source before installing it and keep its private key on the server. See [Apple's certificate trust instructions](https://support.apple.com/en-us/102390) for iPhones. If you already have a trusted certificate for the hostname, use it in place of `tls internal`. Reload Caddy after changing its configuration.

If Caddy runs in Docker, its loopback belongs to its own container. Connect Caddy and Handover to a common Docker network and proxy to `handover:8765`. Keep the proxy off the optional internal speech network.

Open `https://handover.example/api/status` on each device. Resolve any DNS or certificate errors before connecting. Expect the same sync response you saw on the server.

## 3. Pair and verify

- Open your HTTPS site in each browser or desktop app. Select **Settings → Sync**, paste the raw sync key and choose **Connect**. Connecting merges notes already saved in that profile with the server.
- Save a note on one computer, wait for **Synced**, and bring Handover to the foreground on the other. If needed, use **Settings → Sync now**. Only saved notes sync.
- A different origin, browser profile or native app starts with its own storage. To move local notes to the hosted site, export in the original profile and import into a connected one. Treat exports as private plain text.

## Maintain the notebook

The server keeps plain text in SQLite. Docker uses the project’s `handover-data` volume. Keep the same Compose project name when updating or the new instance may start with a different volume. Keep credentials, recordings, exports and backups outside the web root and out of shared archives.

- **Update** the source and run `docker compose up -d --build` with the original project and configuration. If voice is enabled, preserve the [Compose file selection](../ios/README.md#enable-voice-on-the-server) on every command.
- **Back up** with `docker compose stop handover`, then `docker compose cp handover:/data ./handover-backup` into a fresh private destination. Restart with `docker compose start handover`. Preserve the existing volume. If you restore an older database, disconnect and reconnect each app to replay local notes.
- **Rotate the key** by updating `HANDOVER_KEY` and running `docker compose up -d --force-recreate handover`. Reconnect each device. Disconnecting removes that profile's key and keeps local notes. Deleting a note while connected propagates its deletion. The database retains its ID, timestamp and device without the text.
