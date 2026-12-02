# Kapoof Updates

The [Sparkle appcast](https://appitstudio.github.io/kapoof-updates/appcast.xml) and [release notes](https://appitstudio.github.io/kapoof-updates/release-notes.html) are hosted by GitHub Pages. [GitHub Releases](https://github.com/AppitStudio/kapoof-updates/releases) hosts the notarized, EdDSA-signed disk images. The app source is in the private `AppitStudio/kapoof` repository.

## First beta

Use the shared `MacApps/updates/skills/scripts/release.py` runner. The Kapoof installer template is under `MacApps/updates/Kapoof`.

- The release Mac needs the Developer ID identity, the `appit-notary` notarization profile, and the Kapoof Sparkle signing key in the runner's protected key directory.
- Configure Keyper's `window-effects` product (Kapoof Basic) and `stable` track. Store the Kapoof runtime product token under Keychain service `com.appitstudio.keyper.beta.kapoof`. Set `KEYPER_RELEASE_TOKEN` in this repository's Actions secrets using the dedicated track credential.
- Run `status kapoof` to check the source and feed. For the first beta, run `prepare kapoof --version 0.1.0-beta.1 --build BUILD --channel beta` with the next build number, then `build`, `dmg`, and `sign` with `kapoof --version 0.1.0-beta.1`. Use `prepare --scratch` and `feed --dry-run` for a local rehearsal.
- Prepare the feed with `feed kapoof --version 0.1.0-beta.1 --cdata notes.html`. When the beta is approved, run `publish kapoof --version 0.1.0-beta.1 --gh-body notes.md`. The workflow registers the feed with Keyper before deploying it to Pages.
- Install the first beta directly from its DMG. To verify the next beta, check for updates from the first beta while signed into a test license with update access. Confirm the new version is installed and a stable build ignores the beta item.

Retain previous releases in the appcast so Keyper can compare their release dates against update eligibility. Beta enclosures use versioned prerelease tags and the `beta` Sparkle channel. Stable enclosures use versioned tags and the default channel.
