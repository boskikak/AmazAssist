# Installation — AmazAssist Bridge (EN)

1. Upload this repository to a **public GitHub repository**. Copy its actual HTTPS URL (for example `https://github.com/YOUR_ACCOUNT/YOUR_REPOSITORY`).
2. In Home Assistant go to **Settings → Add-ons → Add-on Store → ⋮ → Repositories**. Paste your repository URL and add it.
3. Refresh the add-on store if needed, select **AmazAssist Bridge**, and install it.
4. Open **Configuration**. Replace `PASTE YOUR TOKEN` with a **long random secret**. Save.
5. Start the add-on and inspect the logs for startup errors. Ensure host TCP port **8765** is available.
6. Configure the AmazAssist phone companion app to use `http://HOME_ASSISTANT_IP:8765` and **the same token**. Do not use the Home Assistant web UI port `8123` as the Bridge URL.
7. Ensure a working Assist pipeline with STT is configured in Home Assistant. Test a voice command on the watch.
8. Optionally check `http://HOME_ASSISTANT_IP:8765/health` from your local network.

## Migrating from a local add-on

- Keep the existing add-on running until the GitHub repository is recognized.
- Back up its configuration/token and, if needed, recordings. **Do not run two instances on port 8765.**
- Stop the old add-on, uninstall it, install the GitHub version, and restore the same token/port. Home Assistant may treat them as separate installations.
- Confirm the new add-on starts and that the watch receives a response before removing backups.

## Watch app

The watch app is distributed **separately**. During beta, installation is via a Zepp OS QR code. This repository does not contain a working QR code or watch installer; add the official beta installation link once published.

## Troubleshooting

- `403 forbidden`: verify the shared token in the add-on and phone app.
- Cannot connect: check the phone is on the same LAN, IP address, port mapping, and add-on logs.
- Commands fail: verify the Home Assistant Assist pipeline and STT configuration.
- Never expose unencrypted port `8765` to the public internet.
