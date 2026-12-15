# Cryptography inventory

Every place RussetLeaf relies on cryptography, which algorithm protects it, and what is planned where that algorithm is expected to weaken. It implements ISO/IEC 27001:2022 control 8.24 (use of cryptography) and supports the NIST Cybersecurity Framework 2.0's Data Security category (PR.DS), and it is the inventory that the move to post-quantum algorithms starts from.

## Why the inventory exists

RSA and elliptic-curve cryptography (ECDH, ECDSA, Ed25519, X25519) are expected to be broken by a large quantum computer, and the schedule in NIST IR 8547 deprecates them after 2030 and disallows them after 2035. On 2026-12-02, the White House's Office of the National Cyber Director, the NSA and CISA added that frontier AI models had "disclosed discoveries that impact the security of some cryptography currently in use"; they judged that these "do not present an immediate and widespread threat", named no algorithm, and urged a faster move to post-quantum cryptography. The replacements NIST has standardized are lattice-based: **ML-KEM** (FIPS 203) for key exchange and encryption, and **ML-DSA** (FIPS 204) for signatures. Symmetric ciphers and hashes (AES-256, SHA-256 and longer) are not part of this.

## How a break affects encryption and signatures

- **Encryption and key exchange** protect data that someone can record today. If the algorithm breaks later, the recording can be decrypted then ("harvest now, decrypt later"), so data that must stay secret for years needs a post-quantum algorithm **before** it is encrypted.
- **Signatures and sign-ins** prove who someone is at the moment of use. A later break lets an attacker forge new signatures from then on, but does not expose anything signed, or signed into, earlier. They are replaced when the vendors ship post-quantum keys, and before the algorithm is broken.
- **Hybrid schemes** (for example ML-KEM-768 with X25519) combine a post-quantum and a classical algorithm, so the result is no weaker than the classical one if the newer algorithm turns out to be flawed. The inventory prefers them.

## Inventory

The **Kind** column says what the algorithm does: **symmetric** (not affected), **key exchange** or **encryption** (exposed to recording now), or **signature** (exposed only from the day of a break).

| System | What it protects | Algorithm | Kind | Post-quantum status | Plan |
|---|---|---|---|---|---|
| AWS KMS, S3, RDS and Secrets Manager encryption at rest ([ADR 1043](../phase-1-russetleaf-dev/adr/1043-database-encryption.md)) | Data in AWS | AES-256 | Symmetric | Not affected | None |
| Bitwarden vault | Every password and the break-glass kit's working copy | AES-256 (vault); RSA (sharing the organization's key with members) | Symmetric; encryption | The vault is not affected; the organization key sharing is, in principle | Check Bitwarden's post-quantum plans (below) |
| Break-glass kit copies and Bitwarden exports ([break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md)) | The root credentials outside Bitwarden | `gpg --symmetric`, AES-256, a passphrase | Symmetric | Not affected | None |
| **The backup key** (`age`, from step 2.5; [ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md)) | The daily MariaDB dumps and etcd snapshots (which hold every Secret) in Cloudflare R2 | `age` 1.3 or later, post-quantum hybrid key: ML-KEM-768 with X25519 | Encryption | **Post-quantum hybrid** (decision log, 2026-12-07). The GPG backup key (Cv25519) it replaces encrypted nothing and is retired | Create the key with the break-glass kit before step 2.5 |
| OpenTofu state and plan encryption ([ADR 1054](../phase-1-russetleaf-dev/adr/1054-opentofu-state-and-plan-encryption.md)) | Resource attributes in the state | PBKDF2 and AES-GCM | Symmetric | Not affected | None |
| Workstation disk | Everything on the workstation | LUKS2, AES | Symmetric | Not affected | None |
| SSH to GitHub and GitLab | Git traffic | Session key exchange `sntrup761x25519-sha512` (OpenSSH 9.6's default; GitHub negotiated it on 2026-12-06) | Key exchange | **Post-quantum hybrid already** | Keep OpenSSH current; ML-KEM (`mlkem768x25519-sha256`) arrives with OpenSSH 9.9 and later |
| SSH keys (`ed25519-sk`) and the commit signing key | Pushing, and the commits' signatures | Ed25519 | Signature | Exposed only from a break | Replace when OpenSSH and GitHub accept post-quantum signature keys |
| WireGuard, workstation to router ([ADR 1040](../phase-1-russetleaf-dev/adr/1040-server-network-and-wireguard.md)) | Router administration over the home Wi-Fi | Curve25519, without a preshared key | Key exchange | **Exposed,** for traffic recorded on the home network | A preshared key when the tunnel carries more (below) |
| Security keys (YubiKeys, FIDO2) | Sign-ins to every account | ECDSA P-256 or Ed25519 | Signature | Exposed only from a break | Replace when the accounts and keys support post-quantum credentials |
| Browser TLS to Cloudflare (russetleaf.dev, docs.russetleaf.dev) | Visitors' traffic | Firefox and Cloudflare negotiate X25519 with ML-KEM-768 | Key exchange | **Post-quantum hybrid already**, for browsers that support it | None |
| Cloudflare to the cluster (Cloudflare Tunnel, step 4.3) | Traffic from Cloudflare's edge to the origin | To check | Key exchange | To check | Check before the tunnel is built (below) |
| The AWS CLI, OpenTofu and the cluster to AWS's endpoints | Credentials and data sent to AWS | TLS, key exchange as negotiated | Key exchange | To check | Check before step 2.0's apply (below) |
| Talos node disks: STATE, EPHEMERAL and the `local-path-provisioner` volume ([step 2.2 spec](../specs/phase-1/2.2-talos-cluster.md)) | The nodes' configuration, etcd, container data and local volumes | LUKS2 (`aes-xts-plain64`, Talos's default), its key sealed to the node's TPM 2.0 and bound to PCR 7, the Secure Boot state; enrolled only with Secure Boot on | Symmetric | Not affected: the key is sealed inside the TPM, never sent anywhere | None; a TPM that no longer unlocks means reinstalling the node ([disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md)) |
| UEFI Secure Boot on the nodes ([ADR 1067](../phase-1-russetleaf-dev/adr/1067-talos-secure-boot-keys.md)) | Which boot images the nodes start | Sidero Labs' keys enrolled in each node's firmware; their signatures on Talos's boot images | Signature | Exposed only from a break | Follow Sidero Labs' and the UEFI specification's moves to post-quantum signatures |
| Talos, Kubernetes and the internal PKI ([ADR 1028](../phase-1-russetleaf-dev/adr/1028-internal-pki.md)) | Cluster identities and their TLS: the Talos API, etcd, the API server and the kubelets | Elliptic-curve and RSA certificates from the cluster's CAs (the Talos secrets bundle); TLS from Go 1.26 (Talos 1.14.8 and Kubernetes 1.36.8, checked 2026-12-15), whose default key exchange since Go 1.24 is X25519 with ML-KEM-768 | Signature; key exchange | Signatures exposed only from a break; the key exchange **post-quantum hybrid** by Go's default between Go clients and servers (`talosctl`, `kubectl`, the cluster's components), not yet confirmed by a capture | Confirm the negotiated group when a capture tool supports it (below) |
| Cilium's WireGuard between the nodes ([step 2.2 spec](../specs/phase-1/2.2-talos-cluster.md)) | Pod traffic crossing between nodes | Curve25519, without a preshared key (Cilium sets none) | Key exchange | **Exposed,** for traffic recorded on the server network | Follow Cilium's support for a preshared key or a post-quantum exchange |
| Hubble's TLS (Cilium) | Flow data between the nodes' Hubble servers and Hubble Relay | Certificates from Cilium's own CA, issued by its `hubble-generate-certs` CronJob, renewed every four months; TLS from Go | Signature; key exchange | As for the cluster's TLS above | None |
| GitHub Actions OIDC tokens and signed images (Cosign) | CI's identity in AWS; the images' origin | Elliptic-curve or RSA signatures | Signature | Exposed only from a break | Follow GitHub's and Sigstore's plans |

## Open decisions and checks

- **The tool for the R2 copies (decided 2026-12-07):** `age` 1.3 or later with a post-quantum hybrid key. GnuPG 2.4 on Ubuntu 24.04 has no post-quantum keys, and GnuPG 2.5, which encrypts with composite ML-KEM-768 and X25519 keys (RFC 9980), is a development branch outside Ubuntu's repositories. The project had moved from `age` to GPG on 2026-11-05 so that one tool covers every encryption job ([ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md)); this one job moves back, and the break-glass kit and the vault exports keep `gpg --symmetric`, which is not affected. Moving a GPG key onto a YubiKey (improvement I1-1 in the [improvements list](../phase-1-russetleaf-dev/improvements.md)) is dropped, as no YubiKey holds a post-quantum key. The copies move back to GPG once a stable GnuPG release with post-quantum keys is in Ubuntu's LTS repositories, which each quarterly review of that list checks (improvement I1-16).
- **The WireGuard preshared key (decided 2026-12-07: not for now):** WireGuard's optional preshared key adds a symmetric layer to the key exchange, which protects recorded traffic from a break of Curve25519. The [server network setup guide](../phase-1-russetleaf-dev/setup/server-network.md) leaves it empty: recording the tunnel needs access to the home Wi-Fi, its traffic (the router's administration) does not need to stay secret for years, and the key would be a second secret typed into the router from the second computer. Improvement I1-15 adds it when the tunnel carries more than the router's administration, or a peer joins from outside the home Wi-Fi.
- **Checks, recorded here when done:** Bitwarden's plans for the organization key sharing; the key exchange AWS's endpoints negotiate with the AWS CLI and OpenTofu; Cloudflare Tunnel's key exchange. The Talos and Kubernetes versions installed in step 2.2 are built with Go 1.26 (checked 2026-12-15), whose TLS offers X25519 with ML-KEM-768 first unless disabled; the workstation's OpenSSL 3.0 cannot negotiate ML-KEM, so the group actually used is confirmed with a capture once a tool on the workstation supports it.

## Keeping it current

A change that adds, changes or removes a use of cryptography updates its row in the same pull request ([security policy](policy.md#principles)); the inventory is reviewed with the policy each year, and when a supplier or tool the project uses ships post-quantum algorithms. Risk R17 in the [risk register](risk-register.md) tracks the exposure.

## References

- ONCD, NSA and CISA: ["Joint Statement on Recent Advances in Cryptographic and Cybersecurity Capabilities"](https://www.cisa.gov/news-events/news/joint-statement-recent-advances-cryptographic-and-cybersecurity-capabilities), 2026-12-02, checked 2026-12-06
- NIST: ["FIPS 203: Module-Lattice-Based Key-Encapsulation Mechanism Standard"](https://csrc.nist.gov/pubs/fips/203/final), checked 2026-12-06
- NIST: ["FIPS 204: Module-Lattice-Based Digital Signature Standard"](https://csrc.nist.gov/pubs/fips/204/final), checked 2026-12-06
- OpenSSH: ["Post-Quantum Cryptography"](https://www.openssh.com/pq.html), checked 2026-12-06
- IETF: ["RFC 10042: post-quantum hybrid key exchange for SSH"](https://www.rfc-editor.org/rfc/rfc10042.html), checked 2026-12-06
- GnuPG: ["Plans for Post-Quantum Cryptography in GnuPG"](https://lists.gnupg.org/pipermail/gnupg-users/2026-April/068248.html) (gnupg-users), checked 2026-12-06
- IETF: ["Post-Quantum Cryptography in OpenPGP"](https://datatracker.ietf.org/doc/draft-ietf-openpgp-pqc-17) (published as RFC 9980), checked 2026-12-06
- age: ["age(1) manual"](https://man.archlinux.org/man/age.1.en.txt) (post-quantum keys), checked 2026-12-06
- ISO/IEC 27001:2022, Annex A control 8.24 (a paid standard; not quoted here)
