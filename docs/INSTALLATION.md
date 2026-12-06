# Installation — AmazAssist Bridge (EN)
1. In Home Assistant go to **Settings → Add-ons → Add-on Store → ⋮ → Repositories**. Paste: https://github.com/boskikak/AmazAssist
2. Refresh the add-on store if needed, select **AmazAssist Bridge**, and install it.
3. Open **Configuration**. Replace `PASTE YOUR TOKEN` with a **long random secret**. Save.
4. Start the add-on and inspect the logs for startup errors. Ensure host TCP port **8765** is available.
5. Configure the AmazAssist phone companion app to use `http://HOME_ASSISTANT_IP:8765` and **the same token**. Do not use the Home Assistant web UI port `8123` as the Bridge URL.
6. Ensure a working Assist pipeline with STT is configured in Home Assistant. Test a voice command on the watch.
7. Optionally check `http://HOME_ASSISTANT_IP:8765/health` from your local network.

## Watch app
Search AmazAssist in app store in Zepp. Install and configure url and token.

## Troubleshooting
- `403 forbidden`: verify the shared token in the add-on and phone app.
- Cannot connect: check the phone is on the same LAN, IP address, port mapping, and add-on logs.
- Commands fail: verify the Home Assistant Assist pipeline and STT configuration.
- Never expose unencrypted port `8765` to the public internet.
