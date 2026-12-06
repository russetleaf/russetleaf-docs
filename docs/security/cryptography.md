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
| **The GPG backup key** ([break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md#the-gpg-key)) | From step 2.5, the daily MariaDB dumps and etcd snapshots (which hold every Secret) in Cloudflare R2 | Ed25519 (certification), **Cv25519** (encryption subkey) | Encryption | **Exposed:** copies kept in R2 could be recorded and decrypted later. Nothing is encrypted with it yet | Decide the tool before step 2.5 (below) |
| OpenTofu state and plan encryption ([ADR 1054](../phase-1-russetleaf-dev/adr/1054-opentofu-state-and-plan-encryption.md)) | Resource attributes in the state | PBKDF2 and AES-GCM | Symmetric | Not affected | None |
| Workstation disk | Everything on the workstation | LUKS2, AES | Symmetric | Not affected | None |
| SSH to GitHub and GitLab | Git traffic | Session key exchange `sntrup761x25519-sha512` (OpenSSH 9.6's default; GitHub negotiated it on 2026-12-06) | Key exchange | **Post-quantum hybrid already** | Keep OpenSSH current; ML-KEM (`mlkem768x25519-sha256`) arrives with OpenSSH 9.9 and later |
| SSH keys (`ed25519-sk`) and the commit signing key | Pushing, and the commits' signatures | Ed25519 | Signature | Exposed only from a break | Replace when OpenSSH and GitHub accept post-quantum signature keys |
| WireGuard, workstation to router ([ADR 1040](../phase-1-russetleaf-dev/adr/1040-server-network-and-wireguard.md)) | Router administration over the home Wi-Fi | Curve25519, without a preshared key | Key exchange | **Exposed,** for traffic recorded on the home network | Reconsider the preshared key (below) |
| Security keys (YubiKeys, FIDO2) | Sign-ins to every account | ECDSA P-256 or Ed25519 | Signature | Exposed only from a break | Replace when the accounts and keys support post-quantum credentials |
| Browser TLS to Cloudflare (russetleaf.dev, docs.russetleaf.dev) | Visitors' traffic | Firefox and Cloudflare negotiate X25519 with ML-KEM-768 | Key exchange | **Post-quantum hybrid already**, for browsers that support it | None |
| Cloudflare to the cluster (Cloudflare Tunnel, step 4.3) | Traffic from Cloudflare's edge to the origin | To check | Key exchange | To check | Check before the tunnel is built (below) |
| The AWS CLI, OpenTofu and the cluster to AWS's endpoints | Credentials and data sent to AWS | TLS, key exchange as negotiated | Key exchange | To check | Check before step 2.0's apply (below) |
| Talos, Kubernetes and the internal PKI ([ADR 1028](../phase-1-russetleaf-dev/adr/1028-internal-pki.md)) | Cluster identities and their TLS | Elliptic-curve or RSA certificates; TLS key exchange as negotiated | Signature; key exchange | Signatures exposed only from a break; the key exchange to check | Check the versions installed in step 2.2 |
| GitHub Actions OIDC tokens and signed images (Cosign) | CI's identity in AWS; the images' origin | Elliptic-curve or RSA signatures | Signature | Exposed only from a break | Follow GitHub's and Sigstore's plans |

## Open decisions and checks

- **The tool for the R2 copies (decision, before step 2.5):** GnuPG 2.4 on Ubuntu 24.04 has no post-quantum keys. GnuPG 2.5 encrypts with composite ML-KEM-768 and X25519 keys (RFC 9980), but is a development branch outside Ubuntu's repositories and has no post-quantum signatures yet. `age` 1.3 and later offers hybrid post-quantum recipients (`age1pq1...`), but the project moved from `age` to GPG on 2026-11-05 so that one tool covers every encryption job ([ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md)). The weekly progress review of 2026-12-07 decides; moving the GPG key onto a YubiKey (improvement I1-1 in the [improvements list](../phase-1-russetleaf-dev/improvements.md)) is reconsidered with it, as no YubiKey holds post-quantum OpenPGP keys.
- **The WireGuard preshared key (decision):** WireGuard's optional preshared key adds a symmetric layer to the key exchange, which protects recorded traffic from a break of Curve25519. The [server network setup guide](../phase-1-russetleaf-dev/setup/server-network.md) leaves it empty, because typing it into the router from the second computer spreads a second secret. The tunnel crosses only the home Wi-Fi, so recording it needs access to that network; the review of 2026-12-07 weighs the two (improvement I1-15).
- **Checks, recorded here when done:** Bitwarden's plans for the organization key sharing; the key exchange AWS's endpoints negotiate with the AWS CLI and OpenTofu; Cloudflare Tunnel's key exchange; the key exchange of the Talos and Kubernetes versions installed in step 2.2.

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
