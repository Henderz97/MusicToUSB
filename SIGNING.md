# Code signing policy

**Status** — The SignPath integration is being set up. Versions 2.0.0, 2.0.2 and local preview builds are unsigned. Only releases explicitly marked as signed carry a verified signature.

For releases signed through the Foundation: Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org/).

[Henderz97](https://github.com/Henderz97) maintains the project, reviews external contributions and approves signing requests. Repository and signing accounts must use MFA. Each release requires manual review of its source, build and tag before signing approval.

## Privacy

MusicToUSB stores preferences locally. It has no app analytics or developer-operated server. When you request a download or playlist, yt-dlp contacts the source and associated media services. Those services receive network information including your IP address and the requested resource. Their own privacy policies apply, including [Google's policy](https://policies.google.com/privacy) for YouTube. Copying files to a local drive does not send them to the developer or SignPath.

## Maintainer setup

The [Windows workflow](.github/workflows/windows.yml) checks the executable's product version against the release tag before requesting a signature.

1. After Foundation approval, connect just this GitHub repository using the [SignPath GitHub integration](https://docs.signpath.io/trusted-build-systems/github). Limit submission to this repository and the Windows workflow on release tags.
2. Configure the default artifact as a ZIP containing MusicToUSB.exe at its root. Require product name MusicToUSB and a consistent product version. Sign only the outer executable with Authenticode and timestamping. Require manual approval for every release.
3. In GitHub Settings → Secrets and variables → Actions, store the submitter-only token as the secret SIGNPATH_API_TOKEN. Set repository variables SIGNPATH_ORGANIZATION_ID, SIGNPATH_PROJECT_SLUG and SIGNPATH_POLICY_SLUG to the values assigned in SignPath. Never put the token in a file, issue or build log.
4. Update VERSION in MusicToUSB.py, merge to main, verify the Windows run and push a matching tag such as v2.0.3. Only tag runs request signing. Review and approve the request in SignPath within 110 minutes. The workflow verifies the publisher, timestamp, version and checksum before publishing. Missing settings or a rejected request stop publication.
5. For retries, rerun all jobs on the same tag. Do not move an existing release tag. Check for an existing release or draft before retrying.
