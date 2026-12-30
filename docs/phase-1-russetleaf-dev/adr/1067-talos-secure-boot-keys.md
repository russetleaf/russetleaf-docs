# ADR 1067: Talos Secure Boot with images signed by Sidero Labs

- **Status:** Accepted
- **Date:** 2026-12-10
- **Applies to:** russetleaf.dev
- **Phase:** 1 (step 2.2)

> **Update (2026-12-29):** Talos v1.15.0 was released on 2026-12-23, and the references below cite the v1.14 documentation; they are read again against the v1.15 documentation when the nodes move to 1.15. The release changes the kernel lockdown mode of Secure Boot images: "Secure Boot images no longer have `lockdown=confidentiality` enabled by default." "This change was made to improve compatibility with eBPF tooling under default schematic." "This means that Secure Boot images will now have `lockdown=integrity` enabled by default (implicitly)," "which is the recommended setting for most users." "Users can override it by adding `lockdown=confidentiality` to the kernel command line" "through Image Factory if they require it." ([Talos: Release v1.15.0](https://github.com/siderolabs/talos/releases/tag/v1.15.0), "Secure Boot Lockdown"). The nodes boot Image Factory's images, so from 1.15 they run in `integrity` mode unless the schematic adds the argument; which mode the project keeps is a security control, left to the operator under **Open items**.

## Context

Each node of the on-premises cluster boots Talos with UEFI Secure Boot, and its system partitions are encrypted with keys sealed to its TPM, so the disks unlock only on an untampered boot chain ([ADR 1032](1032-defense-in-depth.md), [ADR 1031](1031-kubernetes-component-hardening.md)). The firmware has to trust the keys that sign the Talos boot image, the unified kernel image (UKI).

Talos offers two ways ([Secure Boot](https://docs.siderolabs.com/talos/v1.14/platform-specific-installations/bare-metal-platforms/secureboot)):

- **Image Factory** "provides Talos images signed with the Sidero Labs SecureBoot key". The firmware is put in setup mode, and the ISO's boot menu entry **Enroll Secure Boot keys: auto** enrolls the keys of Sidero Labs; upgrades use the matching Secure Boot installer image.
- **Own keys:** `talosctl gen secureboot uki` and `talosctl gen secureboot pcr` create a UKI signing key and a PCR signing key, and Talos's `imager` builds a signed ISO and installer from them. Talos warns: "It is important to preserve the UKI signing key and the PCR signing key".

## Decision

- **The nodes boot Image Factory's Secure Boot images, signed by Sidero Labs,** and trust the keys of Sidero Labs, enrolled from the ISO's boot menu.
- The TPM disk keys are enrolled only when Secure Boot is on (`checkSecurebootStatusOnEnroll: true`), as the [step 2.2 spec](../../specs/phase-1/2.2-talos-cluster.md) sets out.

## Alternatives considered

- **The project's own signing keys:** the trust chain stays inside the project, and the firmware trusts no image the project did not sign. But it adds two signing keys that must be kept secret, backed up and rotated, whose loss blocks every upgrade and whose theft defeats Secure Boot; and every Talos upgrade needs an image build with `imager` instead of a download from Image Factory. For a single operator, keeping those keys is a larger risk than trusting the vendor's.
- **No Secure Boot:** the TPM key could then be sealed only to measurements without the Secure Boot state, and a changed boot chain would go undetected; rejected by [ADR 1032](1032-defense-in-depth.md).

## Consequences

- Upgrades stay a download from Image Factory with the same schematic, with no signing step.
- The nodes boot any image Sidero Labs signs, not only the project's schematic: trust in Sidero Labs is recorded in the [supplier register](../../security/suppliers.md) and the [threat model](../../security/threat-model.md).
- If Sidero Labs rotates or revokes its keys, the nodes need the new keys enrolled before they boot images signed with them.
- No signing key enters the cryptography inventory; the TPM-sealed disk keys and the PCR policy do.

## When to revisit

- Sidero Labs' signing key is compromised, or Image Factory stops publishing Secure Boot images.
- A second operator or an audit requires the project to control its own boot chain.
- A requirement to run a custom-built Talos image, which needs the project's own keys anyway.

## Open items

- Before the nodes move to Talos 1.15, pending the operator: whether the schematic adds `lockdown=confidentiality` to the kernel command line, keeping the mode the nodes had before 1.15, or the nodes take 1.15's default, `integrity`. The choice touches a security control and the eBPF tools the cluster runs (Cilium, Falco), so it is written as a decision brief, with the effect of each mode on those tools checked in a local cluster, before the upgrade.

## References

- Sidero Labs: ["Release v1.15.0"](https://github.com/siderolabs/talos/releases/tag/v1.15.0) (Secure Boot images default to `lockdown=integrity`), checked 2026-12-29
- Sidero Labs: ["SecureBoot"](https://docs.siderolabs.com/talos/v1.14/platform-specific-installations/bare-metal-platforms/secureboot) (images signed with the Sidero Labs key, **Enroll Secure Boot keys: auto**, and the own-keys alternative), checked 2026-12-27
- Sidero Labs: ["VolumeConfig"](https://docs.siderolabs.com/talos/v1.14/reference/configuration/block/volumeconfig) (`checkSecurebootStatusOnEnroll`), checked 2026-12-27
