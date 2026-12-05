# AmazAssist Bridge — Home Assistant Add-on

**Version 1.0.0 · Home Assistant OS / Supervised · English / Polski**

[Polski](README_PL.md) · [Installation (EN)](docs/INSTALLATION.md)

AmazAssist Bridge receives voice recordings from the AmazAssist Zepp OS companion app, decodes Opus audio, runs the configured Home Assistant Assist pipeline, and returns responses to the watch.

## Features

- Local-network voice control through Home Assistant Assist
- Opus-to-WAV conversion and Assist processing
- Command responses and error messages on the watch
- Shared-token authentication (`X-Token`)
- `amd64` and `aarch64` add-on builds

## Requirements

- Home Assistant OS or Supervised with the add-on store
- An Assist pipeline configured in Home Assistant (STT required)
- AmazAssist watch and phone companion app (distributed separately; QR installation during beta)
- Phone able to reach the Home Assistant host on TCP port `8765`

## Installation

Follow the [English installation guide](docs/INSTALLATION.md).

**Important:** The watch app is **not included** in this repository. A beta QR code / Zepp Store link will be published separately when available.

## Security and limitations

- **LAN-only beta:** do not expose port `8765` directly to the internet; requests are HTTP, not HTTPS.
- Set a long, unique add-on token and use the same token in the phone companion settings.
- `/health` is public; `/audio` and `/result` require `X-Token`.
- This add-on is for Home Assistant OS / Supervised, not standalone Home Assistant Container.
- Back up your token before removing an older local add-on. Do not run two instances bound to port `8765`.

## Beta feedback

Use GitHub Issues to report bugs. Include Home Assistant version, add-on version, steps to reproduce, and sanitized logs. **Never post tokens, private URLs, or audio recordings.**

## License

A public license has not yet been selected. Please choose and add a `LICENSE` file before announcing the project as open source.
