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

- Before the nodes move to Talos 1.15, pending the operator: whether the schematic adds `lockdown=confidentiality` to the kernel command line, keeping the mode the nodes had before 1.15, or the nodes take 1.15's default, `integrity`. The choice touches a security control and the eBPF tools the cluster runs (Cilium, Falco), so it is the decision brief below, and the upgrade waits for its answer.

    **Decision 1 of 1: the kernel lockdown mode of the Talos 1.15 nodes (pending the operator)**

    **The problem.** Until Talos 1.14, Image Factory's Secure Boot images booted with `lockdown=confidentiality`; from 1.15 they boot with `lockdown=integrity` unless the schematic adds the argument. Lockdown is a kernel control that limits what a privileged process can do to the running kernel. The cluster runs eBPF tools that read kernel data (Cilium for networking and Hubble, Falco's `modern_ebpf` driver for runtime detection), so the stricter mode may stop them working, and the looser mode gives up a protection the nodes had.

    **The standard:**

    - Linux kernel, [The kernel's command-line parameters](https://www.kernel.org/doc/html/latest/admin-guide/kernel-parameters.html), `lockdown=`: "Enable the kernel lockdown feature. If set to integrity, kernel features that allow userland to modify the running kernel are disabled. If set to confidentiality, kernel features that allow userland to extract confidential information from the kernel are also disabled."
    - Linux man-pages, [kernel_lockdown(7)](https://www.man7.org/linux/man-pages/man7/kernel_lockdown.7.html): "The Kernel Lockdown feature is designed to prevent both direct and indirect access to a running kernel image, attempting to protect against unauthorized modification of the kernel image and to prevent access to security and cryptographic data located in kernel memory, whilst still permitting driver modules to be loaded." Its coverage list includes "BPF" and "kprobes".
    - NIST SP 800-53 Rev. 5, SI-7 ([OSCAL catalog](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)): "Employ integrity verification tools to detect unauthorized changes to the following software, firmware, and information:" (followed by the organization's assignment); and SC-39: "Maintain a separate execution domain for each executing system process."
    - Sidero Labs, [Release v1.15.0](https://github.com/siderolabs/talos/releases/tag/v1.15.0), "Secure Boot Lockdown": "This change was made to improve compatibility with eBPF tooling under default schematic." and `lockdown=integrity` is "the recommended setting for most users."
    - No Cilium or Falco documentation on either lockdown mode was found; the pages searched were Falco's [Kernel Events](https://falco.org/docs/concepts/event-sources/kernel/) and [Falco Is Not Starting Up](https://falco.org/docs/troubleshooting/start-up-error/) and Cilium's documentation at `docs.cilium.io`. Only third-party reports (not quoted as a standard) say that `confidentiality` turns off the eBPF helpers that read kernel memory, which Falco's probe uses.

    **Options:**

    - **A: take 1.15's default, `integrity`.** What gets built: nothing in the schematic; the upgrade's check confirms the mode on each node (`talosctl read /sys/kernel/security/lockdown` shows `[integrity]`) and that Cilium and Falco run. Cost: under 0.5 hour; $0. Risk: low to medium; a process with root on a node could read kernel memory, keys held there included, through the interfaces `confidentiality` closes, while changes to the running kernel stay blocked (SI-7's concern). Work later: none. Departure: from the nodes' pre-1.15 mode; none from a standard, since none sets the mode.
    - **B: add `lockdown=confidentiality` to the schematic's kernel arguments.** What gets built: the argument in the Image Factory schematic (`customization.extraKernelArgs`), a new schematic ID in the installer image, and a test in a local cluster that Cilium (with Hubble) and Falco's `modern_ebpf` driver still load and report events. Cost: about 2–3 hours; $0. Risk: medium; if Falco or Cilium cannot load under it, runtime detection or networking fails at the upgrade, and the fallback is option A or a change of Falco's driver. Work later: the test repeated at every Talos, Cilium and Falco upgrade. Departure: from Sidero Labs' recommended default.

    **Recommendation:** A. The kernel's own text puts the protection against changes to the running kernel, the integrity that SI-7 asks for and that Secure Boot and the TPM-sealed keys rest on, in `integrity`, which A keeps; `confidentiality` adds protection of kernel memory against a process that already has root on the node, while it risks turning off the eBPF reads the runtime detection depends on, and Sidero Labs changed the default for that reason. B stays open if a later audit or threat model asks for kernel-memory confidentiality, after the local-cluster test.

## References

- Sidero Labs: ["Release v1.15.0"](https://github.com/siderolabs/talos/releases/tag/v1.15.0) (Secure Boot images default to `lockdown=integrity`), checked 2026-12-29
- Linux kernel: ["The kernel's command-line parameters"](https://www.kernel.org/doc/html/latest/admin-guide/kernel-parameters.html) (`lockdown=`), checked 2026-12-29
- Linux man-pages: ["kernel_lockdown(7)"](https://www.man7.org/linux/man-pages/man7/kernel_lockdown.7.html), checked 2026-12-29
- Sidero Labs: ["SecureBoot"](https://docs.siderolabs.com/talos/v1.14/platform-specific-installations/bare-metal-platforms/secureboot) (images signed with the Sidero Labs key, **Enroll Secure Boot keys: auto**, and the own-keys alternative), checked 2026-12-27
- Sidero Labs: ["VolumeConfig"](https://docs.siderolabs.com/talos/v1.14/reference/configuration/block/volumeconfig) (`checkSecurebootStatusOnEnroll`), checked 2026-12-27
