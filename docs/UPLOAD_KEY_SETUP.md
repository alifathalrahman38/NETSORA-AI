# NETSORA AI — Upload key setup

The project has a newly generated Android upload keystore. Keep the original
`netsora-upload.jks` and its passwords in a secure offline backup. Never
commit the keystore, its passwords, or its Base64 representation to this repo.

## Add the four repository Actions secrets

Open **Settings → Secrets and variables → Actions** in this repository and add:

| Secret name | Value to use |
| --- | --- |
| `ANDROID_KEYSTORE_BASE64` | Full value from `ANDROID_KEYSTORE_BASE64.txt` in the private signing kit |
| `ANDROID_KEYSTORE_PASSWORD` | Store password from `GITHUB_SECRETS.txt` |
| `ANDROID_KEY_ALIAS` | Alias from `GITHUB_SECRETS.txt` |
| `ANDROID_KEY_PASSWORD` | Key password from `GITHUB_SECRETS.txt` |

Do not paste these values into an issue, chat, commit, or workflow file. Do not
upload the signing kit to the repository.

## Build the Google Play bundle

After all four secrets are saved:

1. Open **Actions → NETSORA Android and Windows Agent Builds**.
2. Choose **Run workflow** on the `main` branch.
3. Wait for the `android-play-bundle` job to complete.
4. Download the `NETSORA-AI-Google-Play-AAB` artifact.

The workflow now validates that the decoded keystore can be opened and that
the configured alias exists before running Gradle. If validation fails, check
that the four secret values were copied exactly.

## Important

The generated key is an **upload key**. Back it up securely; losing it can
complicate future updates. Google Play App Signing uses a separate app-signing
key managed by Google when enabled. A successful AAB build does not itself
mean the app is approved or ready for production; complete the Play Console
listing, privacy/data-safety declarations, and device/network testing first.
