# Home Assistant Add-on: AmazAssist Bridge

AmazAssist Bridge connects your Amazfit smartwatch with Home Assistant Assist, allowing you to control your smart home using voice commands directly from your wrist.

## Features

- Voice control from your Amazfit smartwatch.
- Automatic OPUS to WAV conversion.
- Home Assistant Assist integration.
- Text responses displayed on the watch.
- Token-based authentication.
- Automatic voice command processing.
- Stop recording with a simple wrist gesture (a twist and return).

## Installation

Follow these steps to install the add-on on your system:

1. Navigate in your Home Assistant frontend to **Settings → Add-ons → Add-on Store**.
2. Open the menu in the top-right corner and select **Repositories**.
3. Add the following repository:<br>
   https://github.com/boskikak/AmazAssist
4. Find **AmazAssist Bridge** and click it.
5. Click the **INSTALL** button.
6. Open the **Configuration** tab.
7. Set your authentication token.
8. Save the configuration.
9. Start the add-on.

## Configuration

Example add-on configuration:

```yaml
token: "your_secure_token" # or password
```

### Option: `token`

The authentication token used to secure communication between the AmazAssist application and AmazAssist Bridge.<br>
Choose a strong and unique token or password.<br>
The same token must be configured in both the Home Assistant add-on and the AmazAssist application settings in Zepp.

## How to use

After the add-on is installed and running:

1. Install the AmazAssist application on your compatible Amazfit smartwatch.
2. Open the AmazAssist application settings in the Zepp app.
3. Enter the IP address of your Home Assistant server and port 8765.<br>
   Example: `http://192.168.1.100:8765`
4. Enter the authentication token configured in the add-on.
5. Open AmazAssist on your smartwatch.
6. Speak your voice command.
7. Wait for the Home Assistant Assist response.

## How it works

AmazAssist uses the following communication flow:

1. The smartwatch records your voice command.
2. Touch display or spin your wrist to stop voice recording.
3. The recording is transferred to the Zepp app via Bluetooth.
4. The Zepp app sends the audio recording to AmazAssist Bridge.
5. AmazAssist Bridge converts the OPUS recording to WAV.
6. The recording is processed by Home Assistant Assist.
7. The response is returned to the AmazAssist app.
8. Transferred from app to smartwatch response.

Speech recognition and command processing are handled by Home Assistant Assist using your configured voice assistant pipeline.

## Network configuration

AmazAssist Bridge uses TCP port **8765** by default.<br>
The phone running the Zepp app must be able to connect to the AmazAssist Bridge server.

AmazAssist is designed to work within your local network (LAN) or remotely through a VPN connection.

- **Local access:** Your smartphone must be connected to the same local network as your Home Assistant server.
- **Remote access:** A VPN connection to your home network is required when you are away from home.

For security reasons, do not expose the AmazAssist Bridge port directly to the internet.
