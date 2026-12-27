# ADR 1002: Media on S3, code in the image (not EFS)

- **Status:** Accepted
- **Date:** 2026-11-01
- **Applies to:** both sites
- **Phase:** 1. Later: Phase 3 serves aws.russetleaf.dev's media from its own bucket through CloudFront.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** on premises the media are now served through **CloudFront with Origin Access Control** at `media.russetleaf.dev`, not from S3 directly: the bucket stays private under the step 2.1b guardrails, and its policy lets only the distribution read the uploads prefix, AWS's documented pattern ("We recommend that you use OAC") and the same as Phase 3's ([step 5.2 spec](../../specs/phase-1/5.2-wordpress-deployment.md#decisions), decision 1; [decision log](../plan.md#decision-log)).

## Context

WordPress needs somewhere to keep `wp-content`: uploaded media, plus (traditionally) plugins and themes. When WordPress runs on several servers or pods, they must all see the same files. Many WordPress-on-AWS guides, including AWS's own reference architecture for WordPress on EC2 Auto Scaling groups, put `wp-content` on **Amazon EFS**, a shared network filesystem.

This project is containerized and GitOps-managed. Images are signed and pinned by digest, Kyverno requires a read-only root filesystem, Falco alerts on writes to `/usr/src/wordpress`, the code tree the image serves, and every change is promoted through ci and staging. The on-premises environment has no EFS, and `rl-onprem-cp01` has little spare memory.

## Decision

- **WordPress code** (core, plugins, themes) is **built into the container image** in the `russetleaf-wordpress` repo. Plugin installs and updates from the admin screen are disabled (`DISALLOW_FILE_MODS`).
- **Media uploads go to S3** through an offload plugin, served through CloudFront on aws.russetleaf.dev and from S3 on premises.
- **No shared filesystem** is used on either site.

This is the pattern used by large containerized WordPress platforms such as WordPress VIP and Human Made's Altis.

## Alternatives considered

| | EFS (shared `wp-content`) | S3 media + code in the image (chosen) |
|---|---|---|
| What is running | Can change at runtime (admin installs, plugin updates, edited files), drifting from Git | Exactly what is in Git: a signed, scanned image pinned by digest |
| Rollback | Rolling back the image does not roll back files changed on EFS | Roll back the image version |
| Security | A writable code directory is where attackers hide web shells, which persist across restarts | Read-only root filesystem; a compromised pod is replaced clean |
| Performance | PHP reads many small files per request over the network; needs careful OPcache tuning | Code on local disk; media served by the CDN from S3 |
| Cost | ~$0.30/GB-month, plus throughput charges at scale | ~$0.023/GB-month |
| On-premises environment | Needs an NFS server, adding load on 8 GB nodes | Same S3 approach on premises |
| Environments | A shared filesystem per environment, kept in sync | Each environment points at its own bucket |

Also considered:

- **EFS for uploads only** (code in the image, media on EFS): avoids an offload plugin, but keeps EFS's cost, needs NFS on premises, and loses CDN-native media delivery.
- **A persistent volume per pod:** does not work with several replicas, since each pod would see different files.

## Consequences

- **No plugin installs from the admin screen.** Every plugin change is a new image built by CI and promoted through staging. Intended here; a real drawback for sites where editors manage plugins themselves.
- **Plugins that write files** (some caching, form and backup plugins) must be checked before adoption, or given a writable scratch volume.
- **The offload plugin is a key dependency** and must work with a custom S3 endpoint, so ci tests can use the Moto stand-in ([ADR 1053](1053-open-source-tools-by-default.md); LocalStack or MinIO were planned first).
- Rollbacks, security scanning and promotion all work on a single artifact: the image.

## When to revisit

- Non-technical editors need to install or update plugins themselves.
- The site comes to depend on plugins that must write to `wp-content` and have no S3-compatible alternative.
- A move away from containers to a traditional server-based setup.

## Open items

- **Offload plugin choice** (Phase 1 step 5.1): compare **S3-Uploads** (Human Made; writes directly to S3, so no writable uploads folder) and **WP Offload Media Lite** (writes locally first, then copies to S3). Check uploads, thumbnails, deletion, the media URL (S3 on premises, CloudFront on AWS) and custom S3 endpoint support. Record the choice and reasons here, and whether the uploads `emptyDir` is needed.

## References

- AWS: ["Amazon EFS Pricing"](https://aws.amazon.com/efs/pricing/) (EFS Standard storage $0.30 per GB-month in US East (N. Virginia), read from AWS's Price List API offer file for the Region, from which the page draws its table), checked 2026-12-27
- AWS: ["S3 Pricing"](https://aws.amazon.com/s3/pricing/) (S3 Standard $0.023 per GB-month for the first 50 TB in US East (N. Virginia), from the same Price List API offer file), checked 2026-12-27
- AWS: ["aws-samples/aws-refarch-wordpress: This reference architecture provides best practices and a set of YAML CloudFormation templates for deploying WordPress on AWS."](https://github.com/aws-samples/aws-refarch-wordpress) (an Amazon EFS file system shared by the web Auto Scaling group), checked 2026-12-27
- AWS: ["Restrict access to an Amazon S3 origin"](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html) ("We recommend that you use OAC"), checked 2026-12-27
- WordPress: ["Editing wp-config.php"](https://developer.wordpress.org/advanced-administration/wordpress/wp-config/) (`DISALLOW_FILE_MODS` "will block users being able to use the plugin and theme installation/update functionality"), checked 2026-12-27
- Human Made: ["humanmade/S3-Uploads: The WordPress Plugin to Store Uploads on Amazon S3"](https://github.com/humanmade/S3-Uploads) (uploads stored on S3 "instead of the local filesystem"; another S3-compatible endpoint set through the `s3_uploads_s3_client_params` filter), checked 2026-12-27
