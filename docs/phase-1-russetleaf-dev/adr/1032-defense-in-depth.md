# ADR 1032: Defense in depth: controls by trust boundary, and the gaps closed

- **Status:** Accepted (retitled on 2026-12-27, formerly "Defense in depth: controls by layer, and the gaps closed"; retitled on 2026-11-02, formerly "Security by layer (the 4 C's) and the remaining controls")
- **Date:** 2026-11-02
- **Applies to:** both sites, the AWS accounts and the supporting SaaS accounts
- **Phase:** 1 (most controls). Later: Phase 2 adds prompt-injection guardrails; Phase 3 adds the AWS edge and VPC controls.

> **Update ([ADR 1056](1056-aws-root-mfa-two-security-keys.md), 2026-11-06):** the hardware keys are two YubiKey Security Key NFC, registered with every account that supports them ([account sign-in setup guide](../setup/account-sign-in.md)). Two services cannot be keys-only: **GitHub** requires an authenticator code before it accepts keys, so a code stays as its fallback, and **Slack** offers only codes or SMS, so it signs in with Google (Advanced Protection) instead. The registrars are Cloudflare Registrar (russetleaf.dev) and Route 53 Domains (aws.russetleaf.dev).

> **Update ([ADR 1061](1061-credential-rotation.md), 2026-11-17):** passwords are changed on events, not on a schedule, and machine credentials are rotated on a schedule, each with its interval in the credential inventory.

> **Update ([ADR 1040](1040-server-network-and-wireguard.md), 2026-11-02):** the server network is a separate subnet behind a TP-Link ER605 router (the ISP router cannot do VLANs), and the workstation reaches the cluster over WireGuard.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27, the operator's decision, 1032: A):** the controls are summarized **by the threat model's trust boundaries** (B1 to B10), no longer by the four layers called the 4 C's (Cloud, Cluster, Container and Code). This reverses the operator's decision of the same morning, which kept the 4 C's ([pull request #277](https://github.com/russetleaf/russetleaf-docs/pull/277)). No standard the project follows names the 4 C's; NIST defines defense in depth as barriers along the attack vectors, which the trust boundaries already list, and the four layers left the workstation, the backups, the server network and the outside alerting out of the summary. The Context, the first decision, the consequences, the alternatives and the references are rewritten to match; the controls that close the gaps are unchanged.

## Context

Defense in depth places several independent controls in the path of each attack, so a failure of one is caught by another. The NIST glossary gives the definition from SP 800-53 Rev. 5: "An information security strategy that integrates people, technology, and operations capabilities to establish variable barriers across multiple layers and missions of the organization", and, through NISTIR 8183 from ISA/IEC 62443, "The application of multiple countermeasures in a layered or stepwise manner to achieve security objectives. The methodology involves layering heterogeneous security technologies in the common attack vectors to ensure that attacks missed by one technology are caught by another." Neither definition names the layers: no standard the project follows prescribes a set of layer names, and each organization places its barriers on its own attack paths.

The project already lists those paths. Its [threat model](../../security/threat-model.md) is a STRIDE analysis by trust boundary, the structure the OWASP Threat Modeling Cheat Sheet describes: "To properly threat model, one must understand data flows, trust boundaries, and other characteristics of the system", and, for STRIDE, "Apply the six threat categories above to components, data flows, and trust boundaries." Its ten boundaries (B1 to B10) run from the internet to Cloudflare's edge through the workstation, the server network, the backups and the outside alerting services, with the threats at each and the controls that answer them. Summarizing the controls by the same boundaries shows, for each path an attacker can take, the barriers placed on it.

A review of the design against those paths, and against cloud provider, infrastructure, isolation, artifact, image, workload and application-code security, found the design strong in depth but with gaps:

- the project's **other providers** (GitHub, Cloudflare, Google Cloud, Slack, the domain registrar) were not hardened like AWS
- the **network** put the nodes on the same LAN as the devices on the main network; **Secure Boot** and **BIOS passwords** were not decided
- **user namespaces** were not used
- **Helm charts** were not signed or pinned by digest; critical **third-party images** were not mirrored; `packages: write` was not limited to release jobs; Python and PHP dependencies were not **hash-pinned**
- the summarizer's **base image** was not specified
- **Secrets as environment variables** were not prevented
- the sites had **no HTTP security headers**, **no DAST**, no WordPress-specific hardening (user enumeration, keys and salts), and no **OWASP ASVS** mapping
- the controls were not summarized in one place, by the paths an attacker can take

## Decision

- **Summarize the controls by trust boundary** in the overview's "Defense in depth" section (what each boundary protects against, its main controls, and where the details are), matching the [threat model](../../security/threat-model.md), which is STRIDE by trust boundary (B1 to B10). The [statement of applicability](../../security/controls-matrix.md) stays organized by ISO/IEC 27001:2022 Annex A and the NIST Cybersecurity Framework 2.0, and Phase 1 step 8.5 adds its **OWASP ASVS** mapping for the application.
- **SaaS account hardening:** passkeys or hardware security keys for GitHub, Cloudflare, Google, AWS (Identity Center), Slack and the registrar; **registrar lock** on the domain; GitHub organization settings (default workflow token **read-only**, only verified or allow-listed Actions, required reviews, environment protections), managed with OpenTofu's **GitHub provider** where possible; Cloudflare **least-privilege API tokens** and audit-log review; a minimal Google Cloud project; a **quarterly access review** of all of them.
- **Server network and boot:** a **server VLAN** (or separate router subnet) with rules allowing the cluster out to the internet and in from the workstation only, and blocking it from devices on the main network; **Talos Secure Boot images** with the TPM-sealed disk encryption ([ADR 1031](1031-kubernetes-component-hardening.md)); **BIOS passwords**.
- **User namespaces** (`hostUsers: false`) for application pods where the Kubernetes and Talos versions support them (root in a container then maps to an unprivileged user on the node).
- **Artifact integrity:** sign **Helm charts** with cosign (verified in CI before the version-bump pull request) and **pin charts by digest** in `russetleaf-gitops`; grant `packages: write` only to release jobs; **mirror critical third-party images** into GHCR (copied by digest after verifying upstream signatures, then re-signed) for availability and rate limits; **hash-pinned dependencies** (uv's lock file with hashes; `composer.lock`).
- **Image:** a **distroless or slim multi-stage** base for the summarizer.
- **Workload:** **Secrets mounted as files**, not environment variables (Kyverno rule), and least-privilege RBAC on Secrets.
- **Application:**
    - **HTTP security headers**: HSTS at Cloudflare and CloudFront; Content-Security-Policy in report-only mode first, then enforced; X-Content-Type-Options, X-Frame-Options or `frame-ancestors`, Referrer-Policy, Permissions-Policy.
    - **DAST**: OWASP **ZAP** baseline scan of staging in the promotion gate (and once against aws.russetleaf.dev during a demo).
    - **WordPress hardening**: block user enumeration (author archives and the REST `users` endpoint for anonymous visitors); **auth keys and salts** from Secrets Manager, rotated (which signs everyone out); XML-RPC already off.

## Alternatives considered

- **Leaving non-AWS providers at defaults:** they hold the code, DNS, sign-in and alerts; a compromise there bypasses the AWS controls.
- **Flat main network:** simpler, but a compromised node could reach devices on the main network (and vice versa).
- **Signing images only:** leaves charts (which define what runs) unverified.
- **A WAF-only approach to web security:** WAFs do not set browser security policies (CSP, HSTS) or find application flaws the way DAST does.
- **A commercial DAST or ASVS tool:** ZAP's baseline scan is free and enough for this site.
- **The 4 C's** (Cloud, Cluster, Container and Code), the summary's grouping until 2026-12-27: an informal layering model taught in the Linux Foundation's KCSA exam syllabus, which no standard the project follows uses, and which left the workstation, the backups, the server network and the outside alerting outside the summary.
- **The NIST Cybersecurity Framework 2.0 functions as rows:** the Core Functions "GOVERN, IDENTIFY, PROTECT, DETECT, RESPOND, and RECOVER" "organize cybersecurity outcomes at their highest level" (CSWP 29), and the [statement of applicability](../../security/controls-matrix.md) already lists every CSF 2.0 category; a summary by function would repeat it, and would not show which barriers stand on a given attack path.
- **Other structures considered:** the CNCF white paper's lifecycle phases (Develop, Distribute, Deploy and Runtime), which Kubernetes' security page follows, say when a control applies rather than which attack it stops; NIST SP 800-190 organizes container risks by component ("images, registries, orchestrators, containers, and host OSs"), which covers the cluster and its images but not the accounts, the workstation or the backups. Both are used inside the boundaries they cover (step 8.5's SP 800-190 checklist).

## Consequences

- Every control is placed at the trust boundary it guards, in the same structure as the threat model, so a boundary with too few barriers is visible.
- More settings to maintain (headers, CSP reports, mirror jobs, access reviews), mostly automated.
- CSP may break plugins at first; report-only mode finds problems before enforcement.
- Rotating keys and salts signs admins out (acceptable, and done on a schedule).

## When to revisit

- User namespaces are stable since Kubernetes 1.36 (they need Linux 6.3 or later and containerd 2.0 or later, and every volume of the pod must support ID-mapped mounts; Kubernetes, "User Namespaces"), and Phase 1 step 5.2's decision 4A tries them: a `SysctlConfig` document raising `user.max_user_namespaces`, then `hostUsers: false` on the WordPress pods once a test pod runs with it and its volumes. If that test fails, re-check after Talos and Kubernetes upgrades; once the WordPress pods run with them, extend them to the other application pods.
- ~~The router cannot do VLANs: use a separate router or firewall for the server network.~~ Done: [ADR 1040](1040-server-network-and-wireguard.md).

## Open items

- Phase 1 steps 0.1, 0.3, 1.1, 2.2, 2.3, 5.1, 5.2, 5.6, 5.7, 6.1 and 8.5 and Phase 2 step 2.4; Phase 3 steps 1.2, 2.4 and 4.1.

## References

- GitHub: ["Disabling or limiting GitHub Actions for your organization"](https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization) (the read-only default workflow token; actions from verified creators or an allow list), checked 2026-12-27
- Helm: ["Use OCI-based registries"](https://helm.sh/docs/topics/registries/) (installing charts by digest), checked 2026-12-27
- Kubernetes: ["Cloud Native Security and Kubernetes"](https://kubernetes.io/docs/concepts/security/cloud-native-security/), checked 2026-12-27
- Kubernetes: ["User Namespaces"](https://kubernetes.io/docs/concepts/workloads/pods/user-namespaces/) (`hostUsers: false`; "Stable since Kubernetes v1.36"), checked 2026-12-27
- MDN: ["Strict-Transport-Security header"](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security), checked 2026-12-27
- NIST: ["defense in depth"](https://csrc.nist.gov/glossary/term/defense_in_depth) (glossary; the definitions from SP 800-53 Rev. 5 and from ISA/IEC 62443 through NISTIR 8183), checked 2026-12-27
- NIST: ["SP 800-190, Application Container Security Guide"](https://csrc.nist.gov/pubs/sp/800/190/final) (section 3, "Major Risks for Core Components of Container Technologies", and section 4, the countermeasures for each component), checked 2026-12-27
- NIST: ["The NIST Cybersecurity Framework (CSF) 2.0"](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf) (CSWP 29, the Core Functions), checked 2026-12-27
- OWASP: ["OWASP Application Security Verification Standard"](https://asvs.owasp.org/), checked 2026-12-27
- OWASP: ["Threat Modeling Cheat Sheet"](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html) (trust boundaries and STRIDE), checked 2026-12-27
- Sidero Labs: ["SecureBoot"](https://docs.siderolabs.com/talos/v1.14/platform-specific-installations/bare-metal-platforms/secureboot) (Secure Boot with TPM-based disk encryption: "This means the disk will only unlock if SecureBoot remains enabled with the same key set"), checked 2026-12-29
- Sigstore: ["Signing Other Types"](https://docs.sigstore.dev/cosign/signing/other_types/) ("Cosign can sign anything in a registry", Helm charts included), checked 2026-12-27
- ZAP: ["ZAP - Baseline Scan"](https://www.zaproxy.org/docs/docker/baseline-scan/), checked 2026-12-27
