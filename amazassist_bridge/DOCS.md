# Home Assistant Add-on: AmazAssist Bridge

AmazAssist Bridge connects your Amazfit smartwatch with Home Assistant Assist, allowing you to control your smart home using voice commands directly from your wrist.

## Features

- Voice control through Home Assistant Assist.
- Automatic OPUS-to-WAV conversion.
- Automatic voice command processing.
- Command responses and error messages displayed on the smartwatch.
- Shared-token authentication (`X-Token`).
- Support for round and rectangular smartwatch displays.
- Stop recording by tapping the screen or using a simple wrist gesture (a twist and return).

## Requirements

- Home Assistant OS or Supervised with the add-on store.
- A configured Home Assistant Assist pipeline with speech-to-text (STT).
- A compatible Amazfit smartwatch with the AmazAssist application.
- A smartphone with the Zepp application.
- An active Bluetooth connection between the smartwatch and smartphone.
- A local network (LAN) or VPN connection to the Home Assistant server.
- Access to TCP port `8765`.

## Installation

Add the AmazAssist repository to your Home Assistant instance using the button below:

[![Add repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fboskikak%2FAmazAssist)

Alternatively, follow these steps to add the repository manually:

1. Navigate in your Home Assistant frontend to **Settings → Add-ons → Add-on Store**.
2. Open the menu in the top-right corner and select **Repositories**.
3. Add the following repository:<br>
   https://github.com/boskikak/AmazAssist

After adding the repository:

1. Find **AmazAssist Bridge** in the Home Assistant Add-on Store.
2. Click the **INSTALL** button.
3. Open the **Configuration** tab.
4. Set your authentication token.
5. Save the configuration.
6. Start the add-on.

## Configuration

Example add-on configuration:

```yaml
token: "your_secure_token"
```

### Option: `token`

The authentication token used to secure communication between the AmazAssist application and AmazAssist Bridge.

Choose a strong and unique token or password. The same value must be configured in both the Home Assistant add-on and the AmazAssist application settings in Zepp.

This token is specific to AmazAssist Bridge. A Home Assistant long-lived access token is not required.

## How to use

After the add-on is installed and running:

1. Install the AmazAssist application on your compatible Amazfit smartwatch.
2. Open the AmazAssist application settings in the Zepp app.
3. In the **Bridge Server Address** field, enter the IP address of your Home Assistant server and port `8765`.<br>
   Example: `http://192.168.1.100:8765`
4. In the **Access Token/Password** field, enter the authentication token configured in the add-on.
5. Open AmazAssist on your smartwatch.
6. Speak your voice command.
7. Tap the screen or use the wrist gesture to stop recording.
8. Wait for the Home Assistant Assist response.

Voice recording starts automatically when the AmazAssist application is opened.

## How it works

AmazAssist uses the following communication flow:

1. The smartwatch records your voice command.
2. Tap the screen or twist your wrist and return it to its original position to stop recording.
3. The recording is transferred to the Zepp app via Bluetooth.
4. The Zepp app sends the audio recording to AmazAssist Bridge.
5. AmazAssist Bridge converts the OPUS recording to WAV.
6. The recording is processed by Home Assistant Assist.
7. The response is sent back to the Zepp app.
8. The response is transferred to the smartwatch via Bluetooth.

Speech recognition and command processing are handled by Home Assistant Assist using your configured voice assistant pipeline.

The available languages, supported commands, and AI capabilities depend on your Home Assistant Assist configuration.

## Network configuration

AmazAssist Bridge uses TCP port **8765** by default.

The smartphone running the Zepp app must be able to connect to the AmazAssist Bridge server.

AmazAssist is designed to work within your local network (LAN) or remotely through a VPN connection.

- **Local access:** Your smartphone must have network access to your Home Assistant server.
- **Remote access:** A VPN connection to your home network is required when you are away from home.

The default Home Assistant web interface port `8123` is not used for communication with AmazAssist Bridge.

If the add-on's host port has been changed, use the corresponding port in the AmazAssist application settings.

## Security

Communication between the Zepp app and AmazAssist Bridge is protected by shared-token authentication.

The connection uses HTTP by default and is not encrypted.

- Always use a strong and unique authentication token.
- Use AmazAssist only within a trusted local network or through a secure VPN connection.
- Do not share your authentication token.
- Do not expose the AmazAssist Bridge port directly to the internet.

## Privacy

AmazAssist does not operate its own cloud servers.

Voice recordings are transferred from your smartwatch to your smartphone via Bluetooth and then sent to your configured AmazAssist Bridge server.

Only the latest audio files are retained by AmazAssist Bridge. Previous recordings are overwritten when new recordings are processed, preventing the accumulation of audio files.

Speech recognition and command processing may use local or cloud-based services, depending on your Home Assistant Assist configuration.

## Troubleshooting

### The application cannot connect to AmazAssist Bridge

- Make sure AmazAssist Bridge is installed and running.
- Verify the Bridge Server Address in the AmazAssist application settings.
- Make sure the configured TCP port is correct.
- Check that your smartphone can reach the Home Assistant server.
- Make sure your VPN connection is active when accessing Home Assistant remotely.

### Authentication failed

- Verify that the authentication token is identical in both the AmazAssist Bridge configuration and the AmazAssist application settings.
- Check for unintended spaces or typing errors.
- Make sure the add-on configuration has been saved.
- Restart the add-on after changing its configuration.

### The voice command is not recognized

- Make sure speech-to-text (STT) is configured in your Home Assistant Assist pipeline.
- Verify that the correct language is configured.
- Test voice commands directly in Home Assistant Assist.
- Check the AmazAssist Bridge logs for audio conversion or processing errors.

### No response is displayed on the smartwatch

- Verify that the smartwatch is connected to the smartphone via Bluetooth.
- Make sure the Zepp app is running and allowed to operate in the background.
- Check the network connection between the smartphone and AmazAssist Bridge.
- Check the add-on logs for errors.
- Make sure Home Assistant Assist is working correctly.

## Support

If you encounter a problem or would like to suggest an improvement, please open an issue on GitHub:

https://github.com/boskikak/AmazAssist/issues

When reporting an issue, please include:

- Amazfit smartwatch model.
- AmazAssist application version.
- AmazAssist Bridge version.
- A description of the problem.
- Relevant add-on logs, if available.

Do not include authentication tokens or other sensitive information in public issue reports.
