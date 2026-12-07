# AmazAssist Bridge — Home Assistant Add-on

**Version 1.0.0 · Home Assistant OS / Supervised ·

AmazAssist Bridge receives voice recordings from the AmazAssist Zepp OS companion app, decodes audio, runs the configured Home Assistant Assist pipeline, and returns responses to the watch.

## Features
- Local-network voice control through Home Assistant Assist
- Opus-to-WAV conversion and Assist processing
- Command responses and error messages on the watch
- Shared-token authentication (`X-Token`)
- `amd64` and `aarch64` add-on builds
- Stop recording with a simple wrist gesture (a twist and return)

## Requirements
- Home Assistant OS or Supervised with the add-on store
- An Assist pipeline configured in Home Assistant (STT required)
- AmazAssist watch and phone companion app
- Phone able to reach the Home Assistant host on TCP port `8765`

## How to use
After the add-on is installed and running:
1. Install the AmazAssist application on your compatible Amazfit smartwatch.
2. Open the AmazAssist application settings in the Zepp app.
3. Enter the IP address of your Home Assistant server and port 8765.

   Example:

   `http://192.168.1.100:8765`

4. Enter the authentication token configured in the add-on.
5. Open AmazAssist on your smartwatch.
6. Speak your voice command.
7. Wait for the Home Assistant Assist response.

## How it works
AmazAssist uses the following communication flow:
1. The smartwatch records your voice command.
2. The recording is transferred to the Zepp app via Bluetooth.
3. The Zepp app sends the audio recording to AmazAssist Bridge.
4. AmazAssist Bridge converts the OPUS recording to WAV.
5. The recording is processed by Home Assistant Assist.
6. The response is returned to the smartwatch.

