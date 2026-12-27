# ADR 1032: Defense in depth: controls by layer, and the gaps closed

- **Status:** Accepted (retitled on 2026-11-02; formerly "Security by layer (the 4 C's) and the remaining controls")
- **Date:** 2026-11-02
- **Applies to:** both sites, the AWS accounts and the supporting SaaS accounts
- **Phase:** 1 (most controls). Later: Phase 2 adds prompt-injection guardrails; Phase 3 adds the AWS edge and VPC controls.

> **Update ([ADR 1056](1056-aws-root-mfa-two-security-keys.md), 2026-11-06):** the hardware keys are two YubiKey Security Key NFC, registered with every account that supports them ([account sign-in setup guide](../setup/account-sign-in.md)). Two services cannot be keys-only: **GitHub** requires an authenticator code before it accepts keys, so a code stays as its fallback, and **Slack** offers only codes or SMS, so it signs in with Google (Advanced Protection) instead. The registrars are Cloudflare Registrar (russetleaf.dev) and Route 53 Domains (aws.russetleaf.dev).

> **Update ([ADR 1061](1061-credential-rotation.md), 2026-11-17):** passwords are changed on events, not on a schedule, and machine credentials are rotated on a schedule, each with its interval in the credential inventory.

> **Update ([ADR 1040](1040-server-network-and-wireguard.md)):** the server network is a separate subnet behind a TP-Link ER605 router (the ISP router cannot do VLANs), and the workstation reaches the cluster over WireGuard.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27, the operator's decision):** the four layers keep the name **the 4 C's**, cited to the Linux Foundation's Kubernetes and Cloud Native Security Associate (KCSA) exam, whose domain "Overview of Cloud Native Security" (14%) lists the topic "The 4Cs of Cloud Native Security". The 4 C's are an informal layering model, not a formal standard: Kubernetes' own page ["Cloud Native Security and Kubernetes"](https://kubernetes.io/docs/concepts/security/cloud-native-security/) no longer uses them and follows the CNCF white paper, which "defines security controls and practices that are appropriate to different *lifecycle phases*": Develop, Distribute, Deploy and Runtime. The lifecycle phases are a complementary view, of *when* a control applies, beside the layers' view of *where*; no standard the project follows requires a different grouping, so the decision below stands unchanged.

## Context

Defense in depth means layering controls so a failure at one layer is caught at another. For a Kubernetes platform, the layers are commonly named the "4 C's": **Cloud** (the provider and infrastructure), **Cluster** (Kubernetes), **Container** (images and runtime) and **Code** (the application and its dependencies); each depends on the one outside it. The 4 C's are an informal layering model, not a formal standard: the Linux Foundation's KCSA exam teaches them, as the topic "The 4Cs of Cloud Native Security" in its domain "Overview of Cloud Native Security". Kubernetes' own security page now follows the CNCF white paper's lifecycle phases instead (Develop, Distribute, Deploy and Runtime), which say when a control applies rather than where. NIST SP 800-190, the *Application Container Security Guide*, organizes container risks by component, "the core components of container technologies—images, registries, orchestrators, containers, and host OSs", with a section of risks and one of countermeasures for each (and a further section of hardware countermeasures). A review against those layers, and against cloud provider, infrastructure, isolation, artifact, image, workload and application-code security, found the design strong in depth but with gaps:

- the project's **other providers** (GitHub, Cloudflare, Google Cloud, Slack, the domain registrar) were not hardened like AWS
- the **network** put the nodes on the same LAN as the devices on the main network; **Secure Boot** and **BIOS passwords** were not decided
- **user namespaces** were not used
- **Helm charts** were not signed or pinned by digest; critical **third-party images** were not mirrored; `packages: write` was not limited to release jobs; Python and PHP dependencies were not **hash-pinned**
- the summarizer's **base image** was not specified
- **Secrets as environment variables** were not prevented
- the sites had **no HTTP security headers**, **no DAST**, no WordPress-specific hardening (user enumeration, keys and salts), and no **OWASP ASVS** mapping
- the controls were not summarized **by layer**

## Decision

- **Summarize the controls by layer** in the overview's "Defense in depth" section (what each layer protects against, its main controls, and where the details are), and organize the threat model and control matrix (Phase 1 step 8.5) by the same layers, with an **OWASP ASVS** mapping for the application.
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

## Consequences

- Every control is placed in a layer, making gaps visible and the security story easy to follow.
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
- Linux Foundation: ["Kubernetes and Cloud Native Security Associate (KCSA)"](https://training.linuxfoundation.org/certification/kubernetes-and-cloud-native-security-associate-kcsa/) (the domain "Overview of Cloud Native Security" and its topic "The 4Cs of Cloud Native Security"), checked 2026-12-27
- MDN: ["Strict-Transport-Security header"](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security), checked 2026-12-27
- NIST: ["SP 800-190, Application Container Security Guide"](https://csrc.nist.gov/pubs/sp/800/190/final) (section 3, "Major Risks for Core Components of Container Technologies", and section 4, the countermeasures for each component), checked 2026-12-27
- OWASP: ["OWASP Application Security Verification Standard"](https://asvs.owasp.org/), checked 2026-12-27
- Sidero Labs: ["SecureBoot"](https://docs.siderolabs.com/talos/v1.11/platform-specific-installations/bare-metal-platforms/secureboot) (Secure Boot with TPM-based disk encryption), checked 2026-12-27
- Sigstore: ["Signing Other Types"](https://docs.sigstore.dev/cosign/signing/other_types/) ("Cosign can sign anything in a registry", Helm charts included), checked 2026-12-27
- ZAP: ["ZAP - Baseline Scan"](https://www.zaproxy.org/docs/docker/baseline-scan/), checked 2026-12-27
