# ADR 1056: AWS root MFA: two hardware security keys, no authenticator app

- **Status:** Accepted. It supersedes [ADR 1055](1055-aws-root-mfa-synced-authenticator.md).
- **Date:** 2026-11-06
- **Applies to:** the AWS management account's root user, and the operator's IAM Identity Center user
- **Phase:** 1 (step 0.1; the Security Hub check in step 2.1b)

> **Update ([ADR 1059](1059-google-workspace-identity.md), 2026-11-10):** the AWS root email addresses are no longer in the operator's personal Google Account: each AWS account's root email is a Google group on russetleaf.dev in Google Workspace, with the operator as member. The Advanced Protection point below now applies to the Workspace account that receives those groups' mail.

## Context

[ADR 1055](1055-aws-root-mfa-synced-authenticator.md) kept Google Authenticator, with cloud sync on, as the root user's main factor, because the only security key lived in the safe and opening it for every sign-in was impractical. It accepted three costs: an authenticator code can be phished at AWS's sign-in page, the synced codes sit in the same Google Account as the root email address, and Security Hub's CIS control **IAM.6** (hardware MFA for the root user) had to be suppressed.

The operator now has a **second YubiKey**, carried on the keychain (`yubikey-primary`). With one key at hand and one in the safe, the reason for the authenticator app is gone.

## Decision

- **The root user's MFA devices are two YubiKeys,** both **YubiKey Security Key NFC** (FIDO2 and U2F only), registered as security keys: **`yubikey-primary`**, carried on the keychain, for sign-ins, and **`yubikey-backup`** as the backup, kept in the safe. The same names are used for the keys' device names on every account and in Bitwarden. **No authenticator app (virtual MFA device) is registered**, and the Google Authenticator entry for root is deleted.
- **Both keys have a FIDO2 PIN,** so a lost or stolen key cannot be used without it (and the root password, in Bitwarden, is still needed).
- **Changing over:** register `yubikey-primary` on root first, confirm a sign-in with it, then remove the virtual MFA device, so root always has a working factor.
- **IAM.6 is not suppressed:** with only hardware MFA on root, the control should pass; step 2.1b checks it.
- **The Google Account stays in Advanced Protection,** with both YubiKeys registered: it still holds the root email address, which is AWS's recovery path when both keys are lost.
- **The IAM Identity Center user** signs in with **`yubikey-primary`**, with `yubikey-backup` registered as the backup; a phone passkey is optional (decision log, 2026-11-09).

## Alternatives considered

- **Keep the synced authenticator app** ([ADR 1055](1055-aws-root-mfa-synced-authenticator.md)): restores codes on a new phone, but leaves root phishable through a code and its factor in the Google Account; `yubikey-primary` now gives the same convenience without either cost.
- **Keep the app as a third factor:** AWS accepts any registered device, so a third, phishable factor weakens root to the level of that factor; two keys in different places already cover the loss of one.
- **A third security key:** more protection against losing both, but AWS's email-and-phone recovery already covers that rare case.

## Consequences

- **The same two keys secure the project's other accounts** wherever a service supports them ([account sign-in setup guide](../setup/account-sign-in.md)).
- **Root cannot be phished:** a security key answers only AWS's real sign-in page.
- **No root factor is stored in the Google Account or on the phone,** and the accepted risk of [ADR 1055](1055-aws-root-mfa-synced-authenticator.md) no longer exists.
- **Security Hub's CIS score** includes IAM.6 as passed, with nothing suppressed for root.
- **`yubikey-primary` travels,** so it is more likely to be lost: the PIN protects it, `yubikey-backup` covers the loss, and a lost key is removed from root (and from the other accounts it is registered with) at once.
- **Losing both keys** means AWS's recovery through the root email address and the account's phone number, as before.

## When to revisit

- A second person needs root or administrator access: give each person their own keys, and consider a shared, separately protected root mailbox.
- AWS changes the MFA options for root (for example, passkeys tied to a platform account).

## References

- AWS: ["AWS Multi-factor authentication in IAM"](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_mfa.html) (up to eight MFA devices of any type; one is enough to sign in), checked 2026-12-27
- AWS: ["Multi-factor authentication for AWS account root user"](https://docs.aws.amazon.com/IAM/latest/UserGuide/enable-mfa-for-root.html) (recovery through the root user's email address and phone number), checked 2026-12-27
- AWS: ["Security Hub CSPM controls for AWS Identity and Access Management"](https://docs.aws.amazon.com/securityhub/latest/userguide/iam-controls.html) (IAM.6: "passkeys, security keys, and hardware time-based one-time password (TOTP) tokens are treated as hardware MFA devices"), checked 2026-12-27
- Google: ["Common questions with Advanced Protection Program"](https://support.google.com/accounts/answer/7539956), checked 2026-12-27
- Yubico: ["Security Key NFC by Yubico"](https://www.yubico.com/product/security-key-nfc-by-yubico-black/) (FIDO2 and U2F only), checked 2026-12-27
