# Unibet Poker Linux

Unofficial Linux launcher for the unmodified Windows client offered by [Unibet France](https://www.unibet.fr/poker). Not affiliated with Unibet or Relax Gaming. It does not automate login, wagers or gameplay.

## Installation

Download the x86-64 `.deb` from [Releases](https://github.com/AndreaBeyer/Unibet-Poker-Linux/releases/latest). Open **Unibet Poker (Linux)** from your application menu and click **Télécharger Unibet**. The launcher fetches the official Windows installer, a private Wine runtime and DXVK. No system Wine, Steam or Windows VM is required. Your Betclic installation and other Wine profiles are not used.

Debian 13 (x86-64) was used for testing. The package targets recent Debian- and Ubuntu-based distributions with compatible Vulkan drivers. To try the software renderer, use `unibet-poker-linux --software`. The client and the Wine and DXVK runtimes are downloaded, not included in the package. The launcher imports the icon locally from the downloaded client; the package only ships its own generic green card icon.

Data and logs live in the per-user `unibet-poker-linux` data folder (normally `~/.local/share/unibet-poker-linux`). The installer checksum is pinned. If Unibet changes its installer, verify the new official download and update the pin before making a new build.

To build: `./packaging/build-deb.sh`. Parts of this project are adapted from [Betclic Poker Linux](https://github.com/AndreaBeyer/Betclic-Poker-Linux) under MIT.
