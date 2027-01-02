# AmazAssist Beta

Control Home Assistant from your Amazfit watch. Speak a command, then read the reply on your watch or hear it on a compatible model.

**[Watch app: packages and QR codes](./amazassist-app-beta/) · [Watch app changelog](./amazassist-app-beta/CHANGELOG.md) · [Bridge changelog](./amazassist_bridge/CHANGELOG.md) · [Stable channel](https://github.com/boskikak/AmazAssist/tree/main)**

> [!IMPORTANT]
> Use **AmazAssist Beta** on your watch with **AmazAssist Bridge Beta** in Home Assistant. Upgrading from a shared token? [Configure individual accounts](#2-set-up-individual-accounts) before sending a command.

## Choose a beta

Install and update **Bridge** through Home Assistant. For the **watch app**, choose a [version folder](./amazassist-app-beta/). Each folder contains its own `.zpk` packages and QR codes. To reinstall an older build, scan the code for your model from that version's folder.

For example, `2027.1.0b` is the first beta of January 2027, followed by `2027.1.1b`. Check both changelogs for compatibility before switching versions.

## Before you start

- A Home Assistant installation with access to the app (add-on) store on `amd64` or `aarch64`.
- An Assist pipeline with speech-to-text (STT). For spoken replies, also configure text-to-speech (TTS).
- A compatible Amazfit watch paired with the Zepp app on your phone.
- A home network or VPN connection from your phone to Bridge (default TCP port: `8765`).

## 1. Install AmazAssist Bridge Beta

[![Add the beta repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fboskikak%2FAmazAssist%23beta)

To add the repository manually, open the Home Assistant app store (formerly the Add-on Store), select **⋮ → Repositories** and paste the full URL, including `#beta`:

```text
https://github.com/boskikak/AmazAssist#beta
```

Find **AmazAssist Bridge Beta** and select **Install**. Open **Configuration** before starting Bridge.

## 2. Set up individual accounts

**The old shared Bridge token no longer works.** Add at least one person, even if you use AmazAssist on your own.

1. **Each user:** In your Home Assistant profile, go to **Security → Long-lived access tokens**. Create a token and copy it for use in both Bridge and Zepp.
2. **Administrator:** In Bridge, open **People** (`users`). For each person, enter a unique name (`name`) and their token (`ha_token`). The name labels the logs. The token determines whose Home Assistant account runs the commands.
3. Keep **Home Assistant Core address** (`ha_url`) at `http://homeassistant:8123` unless Core uses HTTPS. In that case, enter the HTTPS address without `/api`.
4. Save the settings and start or restart Bridge.

## 3. Install the watch app in Zepp

1. On another screen, open the [version folder](./amazassist-app-beta/) and find the **QR code for your model**. For example, a Bip 6 uses the **Bip 6 / Active 2 Square** package.
2. On your phone, open **Zepp → Profile → Settings → About** and tap the Zepp icon seven times to enable [Developer Mode](https://docs.zepp.com/docs/guides/tools/zepp-app/).
3. Select your paired watch in Zepp. Open **Developer Mode → Scan**, scan the QR code and confirm the installation.
4. Open the **AmazAssist Beta** settings in Zepp and fill in both fields:

   | Zepp setting | What to enter |
   | --- | --- |
   | **Bridge Server Address** | Your Home Assistant host’s LAN address with the **Bridge port**, e.g. `http://192.168.1.100:8765`. Use your own IP, not the example. |
   | **Home Assistant token** | The same long-lived token entered for this person in Bridge. |

> [!TIP]
> Keep Bridge on your private network. Use a VPN away from home. Never forward the Bridge port to the internet.

## Try a voice command

Open **AmazAssist Beta** on the watch, say “Turn on the living room light” and tap the display or turn your wrist to stop recording. Zepp receives the audio over Bluetooth and forwards it to Bridge. Home Assistant Assist processes the command and sends the reply back through Bridge and Zepp.

- **Spoken replies:** Enable **Voice response** in Zepp. Under **Silent response gesture**, choose which gesture returns text only. The other gesture requests text and speech.
- **Follow-up questions:** If your Assist agent supports context, ask “What’s the temperature in the living room?” Then reopen the app and ask “And in the bedroom?”

## Optional: MQTT discovery

To see an AmazAssist device for each configured person in Home Assistant, enable **Discover MQTT** in Bridge, enter your broker settings and restart Bridge. Use MQTT credentials, not a Home Assistant token.

You can select an **Assist pipeline** for each person and check **Assist status**, **Last seen** and **Total processing time**. MQTT is not required for voice commands.


## Report a beta issue

[Open an issue](https://github.com/boskikak/AmazAssist/issues/new) with your watch model, phone OS, Zepp version, AmazAssist Beta version and Bridge Beta version. Describe what you expected and where the command stopped. Remove tokens, account details and private transcripts from logs before posting.
