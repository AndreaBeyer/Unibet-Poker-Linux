# Unibet Poker Linux

Unofficial Linux launcher for the unmodified Windows client offered by [Unibet France](https://www.unibet.fr/poker). Not affiliated with Unibet or Relax Gaming. It does not automate login, wagers or gameplay.

## Installation

Download the x86-64 `.deb` from [Releases](https://github.com/AndreaBeyer/Unibet-Poker-Linux/releases/latest). Open **Unibet Poker (Linux)** from your application menu and click **Télécharger Unibet**. The launcher fetches the official Windows installer, a private Wine runtime and DXVK. No system Wine, Steam or Windows VM is required. Your Betclic installation and other Wine profiles are not used. On launch, the launcher requests foreground activation once, respecting the desktop’s focus policy.

Debian 13 (x86-64) was used for testing. The package targets recent Debian- and Ubuntu-based distributions with compatible Vulkan drivers. To try the software renderer, use `unibet-poker-linux --software`. The client and the Wine and DXVK runtimes are downloaded, not included in the package. The launcher imports the icon locally from the downloaded client; the package only ships its own generic green card icon.

Data and logs live in the per-user `unibet-poker-linux` data folder (normally `~/.local/share/unibet-poker-linux`).

If Unibet Poker crashes, reopen it from the same launcher. The launcher stops the dedicated Wine session when the client exits and retries any interrupted cleanup at the next start, without stopping Betclic or other Wine profiles.

Si Unibet Poker plante, relance-le depuis la même icône. Le lanceur ferme sa session Wine dédiée à la sortie du client et reprend le nettoyage au prochain démarrage si celui-ci a été interrompu, sans arrêter Betclic ni les autres profils Wine.

## Client update or repair / Mise à jour ou réparation

On normal graphical startup, the launcher compares the three-component ProductVersion of the installed client with the official installer, using only small HTTP range reads. It offers **Retélécharger** or **Annuler** when a newer version is confirmed. No full download without confirmation. An unavailable check does not block launch. Builds that keep the same ProductVersion or have not yet reached the official installer cannot be detected this way.

Au démarrage graphique, le lanceur compare les trois composantes de version du client et de l’installateur officiel en lisant seulement de petites portions du fichier. Si une version plus récente est confirmée, il propose **Retélécharger** ou **Annuler**. Aucun téléchargement complet sans accord ; une vérification indisponible ne bloque pas le lancement. Les correctifs conservant le même ProductVersion ou pas encore publiés dans l’installateur officiel ne peuvent pas être détectés ainsi.

If an update fails or the client stops launching after an update, close Unibet Poker, then right-click its launcher icon in the dock or app menu and select **Redownload the Unibet client**. Confirm to reinstall from the official source into the existing Wine profile. The launcher checks the Relax Gaming signature before starting the installer. If the signer certificate changes, a launcher update is required.

Si une mise à jour échoue ou qu’Unibet ne se lance plus après celle-ci, ferme Unibet Poker, puis fais un clic droit sur son icône dans le dock ou dans le menu des applications et choisis **Retélécharger le client Unibet**. Confirme pour réinstaller le client officiel dans le profil Wine existant. Le lanceur vérifie la signature de Relax Gaming avant l’installation. Si le certificat de signature change, il faut mettre à jour le lanceur.

To build: `./packaging/build-deb.sh`. Parts of this project are adapted from [Betclic Poker Linux](https://github.com/AndreaBeyer/Betclic-Poker-Linux) under MIT.
