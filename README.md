# AmazAssist Bridge — Home Assistant Add-on

**Version 1.0.0 · Home Assistant OS / Supervised ·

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
- AmazAssist watch and phone companion app
- Phone able to reach the Home Assistant host on TCP port `8765`

## Installation
Follow the [English installation guide](docs/INSTALLATION.md).

## Security and limitations
- **LAN-only** do not expose port `8765` directly to the internet; requests are HTTP, not HTTPS.
- Set a long, unique add-on token and use the same token in the phone companion settings.
- `/health` is public; `/audio` and `/result` require `X-Token`.
- This add-on is for Home Assistant OS / Supervised, not standalone Home Assistant Container.
- Back up your token before removing an older local add-on. Do not run two instances bound to port `8765`.

## License
AmazAssist is licensed under the MIT License.
See the [LICENSE](LICENSE) file for details.

Copyright © 2026 Michał Kąkol (boskikak).
