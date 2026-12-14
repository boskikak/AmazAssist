# AmazAssist Bridge — Home Assistant Add-on

**Version 1.0.0 · Home Assistant OS / Supervised**

AmazAssist Bridge receives voice recordings from the AmazAssist Zepp OS companion app, converts the audio, processes voice commands using the configured Home Assistant Assist pipeline, and returns responses to the smartwatch.

## Features

- Voice control through Home Assistant Assist.
- OPUS-to-WAV conversion and Assist processing.
- Command responses and error messages displayed on the smartwatch.
- Shared-token authentication (`X-Token`).
- Support for `amd64` and `aarch64` architectures.
- Stop recording with a simple wrist gesture (a twist and return).

## Requirements

- Home Assistant OS or Supervised with the add-on store.
- A configured Home Assistant Assist pipeline with speech-to-text (STT).
- A compatible Amazfit smartwatch with the AmazAssist application.
- A smartphone with the Zepp application.
- A local network (LAN) or VPN connection to the Home Assistant server.
- Access to TCP port `8765`.

## Installation

Add the AmazAssist repository to your Home Assistant instance using the button below:

[![Add repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fboskikak%2FAmazAssist)

1. Find **AmazAssist Bridge** in the Home Assistant Add-on Store.
2. Click the **INSTALL** button.
3. Open the **Configuration** tab.
4. Set your authentication token.
5. Save the configuration.
6. Start the add-on.

## How to use

After the add-on is installed and running:

1. Install the AmazAssist application on your compatible Amazfit smartwatch.
2. Open the AmazAssist application settings in the Zepp app.
3. Enter the IP address of your Home Assistant server and port `8765`.<br>
   Example: `http://192.168.1.100:8765`
4. Enter the authentication token configured in the add-on.
5. Open AmazAssist on your smartwatch.
6. Speak your voice command.
7. Tap the screen or use the wrist gesture to stop recording.
8. Wait for the Home Assistant Assist response.

## How it works

AmazAssist uses the following communication flow:

1. The smartwatch records your voice command.
2. The recording is transferred to the Zepp app via Bluetooth.
3. The Zepp app sends the audio recording to AmazAssist Bridge.
4. AmazAssist Bridge converts the OPUS recording to WAV.
5. The recording is processed by Home Assistant Assist.
6. The response is sent back to the Zepp app.
7. The response is transferred to the smartwatch via Bluetooth.

## Network configuration

AmazAssist Bridge uses TCP port **8765** by default.

AmazAssist is designed to work within your local network (LAN) or remotely through a VPN connection.

- **Local access:** Your smartphone must be connected to the same local network as your Home Assistant server.
- **Remote access:** A VPN connection to your home network is required when you are away from home.

For security reasons, do not expose the AmazAssist Bridge port directly to the internet.

## Documentation

For detailed installation and configuration instructions, see the [AmazAssist Bridge documentation](amazassist_bridge/DOCS.md).
