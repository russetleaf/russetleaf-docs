# WordPress media in S3, not on a shared file system

> [!IMPORTANT]
> Draft, not published. Where and how the write-ups are published waits on decision 1 of the [step 8.9 spec](../specs/phase-1/8.9-knowledge-sharing.md#decisions), so this page is left out of the docs site's build (`exclude_docs` in `mkdocs.yml`) and out of its navigation. Before publication, the verifier checks every figure and quotation against its source, the operator reviews and edits the text, the links to code are pinned to a tagged commit, and the section "What running it showed" is filled in from the measured results. Every fact below comes from the linked ADRs and specs as of December 29, 2026.

<!-- Byline: the copyright holder named in ADR 1049, linked to step 5.10's "about this project" page, added at publication. -->

Every WordPress site that runs on more than one server or pod has to answer the same question: where does `wp-content` live, so that every copy of the site sees the same uploaded images, plugins and themes? This write-up explains how the RussetLeaf project answered it for russetleaf.dev, a WordPress site on a three-node Talos Kubernetes cluster, and why it did not follow the most common answer on AWS, a shared Amazon EFS file system. The decision is recorded in [ADR 1002](../phase-1-russetleaf-dev/adr/1002-s3-media-not-efs.md).

## The problem

WordPress keeps two kinds of files in `wp-content`: code (plugins and themes) and uploaded media. A traditional single-server installation writes both to local disk, and the admin screen can install and update plugins in place. Once the site runs as several replicas, each replica needs the same files, and a file written by one must be visible to the others.

The usual answer on AWS is a shared network file system. AWS's own reference architecture for WordPress on EC2 Auto Scaling groups puts `wp-content` on an Amazon EFS file system shared by the web servers ([ADR 1002](../phase-1-russetleaf-dev/adr/1002-s3-media-not-efs.md), its context and references).

The project's constraints made that answer a poor fit ([ADR 1002](../phase-1-russetleaf-dev/adr/1002-s3-media-not-efs.md)):

- **Images are the unit of change:** every image is signed and pinned by digest, and every change is promoted through the `ci` and staging environments before production.
- **The code tree is read-only:** Kyverno requires a read-only root filesystem, and Falco alerts on any write to `/usr/src/wordpress`, the code tree the image serves.
- **The on-premises environment has no EFS,** and its nodes have 8 GB of memory each, with little to spare for an NFS server.

## The options weighed

[ADR 1002](../phase-1-russetleaf-dev/adr/1002-s3-media-not-efs.md) compared a shared `wp-content` on EFS with media in S3 and code built into the image:

| | EFS (shared `wp-content`) | S3 media and code in the image (chosen) |
|---|---|---|
| What is running | Can change at runtime (admin installs, plugin updates, edited files), drifting from Git | Exactly what is in Git: a signed, scanned image pinned by digest |
| Rollback | Rolling back the image does not roll back files changed on EFS | Roll back the image version |
| Security | A writable code directory is where attackers hide web shells, which persist across restarts | Read-only root filesystem; a compromised pod is replaced clean |
| Performance | PHP reads many small files per request over the network | Code on local disk; media served by a CDN from S3 |
| Storage cost (`us-east-1`) | $0.30 per GB-month for EFS Standard, plus throughput charges at scale | $0.023 per GB-month for S3 Standard |
| On-premises environment | Needs an NFS server on 8 GB nodes | The same S3 approach as on AWS |

Two narrower options were also set aside ([ADR 1002](../phase-1-russetleaf-dev/adr/1002-s3-media-not-efs.md)):

- **EFS for uploads only,** with code in the image: it avoids an offload plugin, but keeps EFS's cost, needs NFS on premises, and gives up serving media directly from a CDN.
- **A persistent volume per pod:** it does not work with several replicas, since each pod would see different files.

## What was built

### Code in the image

WordPress core, plugins and themes are built into the container image in the `russetleaf-wordpress` repository, and installing or updating plugins from the admin screen is turned off with `DISALLOW_FILE_MODS` ([ADR 1002](../phase-1-russetleaf-dev/adr/1002-s3-media-not-efs.md)). The image serves WordPress from `/usr/src/wordpress`, read-only, following the official image's "Static image / updates-via-redeploy" pattern, with writable `emptyDir` volumes only for temporary files, Apache's run and lock paths and PHP's sessions ([step 5.1 spec](../specs/phase-1/5.1-wordpress-image.md), Approach). A plugin change is a new image, built by CI, scanned, signed and promoted like any other change.

### Media written straight to S3

The offload plugin is Human Made's S3-Uploads, chosen over WP Offload Media Lite in step 5.1 ([step 5.1 spec](../specs/phase-1/5.1-wordpress-image.md#decisions), decision 2, answered on December 27, 2026). The difference that decided it is where an upload lands first: S3-Uploads writes directly to S3, so the pod needs no writable uploads folder, only `/tmp` for image processing, while WP Offload Media Lite writes to local disk first and then copies to the bucket. S3-Uploads also accepts a custom S3 endpoint, which lets the `ci` tests run against the Moto stand-in rather than real S3 ([ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)).

One detail matters for any bucket built to AWS's current defaults: S3-Uploads sends the `public-read` ACL unless told otherwise, and a bucket with ACLs disabled (Object Ownership `BucketOwnerEnforced`) refuses it. The image sets `S3_UPLOADS_OBJECT_ACL` to `bucket-owner-full-control`, the only ACL such a bucket accepts. Moto does not enforce the setting, so the refusal is tested against real S3 in staging and production ([step 5.1 spec](../specs/phase-1/5.1-wordpress-image.md), Approach; [step 5.2 spec](../specs/phase-1/5.2-wordpress-deployment.md), facts checked on December 27, 2026).

### Media served through CloudFront from a private bucket

[ADR 1002](../phase-1-russetleaf-dev/adr/1002-s3-media-not-efs.md) first planned to serve the on-premises site's media from S3 directly. The bucket, though, is private under the organization's guardrails: Block Public Access, the `BlockS3PublicAccess` policy and the `IdentityPerimeter` resource control policy. Step 5.2 weighed four ways to reach it ([step 5.2 spec](../specs/phase-1/5.2-wordpress-deployment.md#decisions), decision 1):

- **CloudFront with Origin Access Control** at `media.russetleaf.dev` (chosen): AWS's documented pattern for a private bucket behind a CDN ("We recommend that you use OAC"), and the one Phase 3 uses for aws.russetleaf.dev.
- **A Cloudflare Worker signing requests to S3:** code of the project's own and a key to rotate, and every image request counts against the free plan's 100,000 requests a day, past which images fail until midnight UTC.
- **A public bucket policy:** a departure from the AWS guardrails that keep every bucket private.
- **Media proxied through the WordPress pods:** no new component, but every image request reaches the cluster.

The bucket policy lets only the distribution (the service principal `cloudfront.amazonaws.com`, with `AWS:SourceArn` set to the distribution) read objects under `uploads/`, so the bucket stays private and no guardrail changes. The distribution runs on CloudFront's Free flat-rate plan, at $0 a month for 1 million requests and 100 GB "with no overage charges", which requires an AWS WAF web ACL. The media hostname is a DNS-only record in Cloudflare, so Cloudflare serves the site and CloudFront serves the media ([step 5.2 spec](../specs/phase-1/5.2-wordpress-deployment.md), Approach; [ADR 1002](../phase-1-russetleaf-dev/adr/1002-s3-media-not-efs.md), Update of December 27, 2026).

Keeping the readable prefix to `uploads/` had a consequence worth knowing: WordPress writes personal-data export files under the uploads folder by default, which would have put them behind the CDN. A must-use plugin moves them to `wp-personal-data-exports/` at the bucket's root, outside the prefix the distribution may read ([step 5.2 spec](../specs/phase-1/5.2-wordpress-deployment.md#decisions), decision 8).

### Versions, lifecycle and storage class

The media bucket is versioned, so an overwritten or deleted file can be recovered, and old versions are deleted after 90 days, so versioning does not keep every overwrite forever. Media stays in S3 Standard: the files are small, frequently served through the CDN and mostly under the 128 KB below which Intelligent-Tiering does not tier objects. Every bucket also aborts incomplete multipart uploads after 7 days ([ADR 1042](../phase-1-russetleaf-dev/adr/1042-s3-versioning-lifecycle-and-storage-classes.md)).

### Code

<!-- Link each file at a tagged commit once steps 5.1 and 5.2 are merged, as the step 8.9 spec asks. -->

- The image and its S3-Uploads settings: `russetleaf-wordpress/Dockerfile`, `russetleaf-wordpress/composer.json` and the project's `wp-config.php`.
- The media bucket, the distribution, its Origin Access Control and the web ACL: `russetleaf-infra/envs/onprem`.
- The Deployment and its overlay: `russetleaf-gitops/apps/wordpress/`.

## What it costs

- **Storage:** S3 Standard at $0.023 per GB-month against $0.30 for EFS Standard, both in `us-east-1` as read on December 27, 2026 ([ADR 1002](../phase-1-russetleaf-dev/adr/1002-s3-media-not-efs.md)); at this site's data size, a matter of cents a month ([ADR 1042](../phase-1-russetleaf-dev/adr/1042-s3-versioning-lifecycle-and-storage-classes.md)).
- **Delivery:** $0 a month on CloudFront's Free flat-rate plan, within 1 million requests and 100 GB a month ([step 5.2 spec](../specs/phase-1/5.2-wordpress-deployment.md#decisions), decision 1).
- **No plugin installs from the admin screen:** every plugin change is a new image through staging. That is intended here, and a real drawback for a site whose editors manage plugins themselves ([ADR 1002](../phase-1-russetleaf-dev/adr/1002-s3-media-not-efs.md)).
- **Plugins that write files** (some caching, form and backup plugins) must be checked before adoption, or given a writable scratch volume.
- **The offload plugin is a key dependency,** and its custom-endpoint support is what makes the `ci` tests possible.
- **Deleted media can be recovered for 90 days,** not indefinitely ([ADR 1042](../phase-1-russetleaf-dev/adr/1042-s3-versioning-lifecycle-and-storage-classes.md)).

In return, rollbacks, security scanning and promotion all work on a single artifact, the image, and a compromised pod is replaced by a clean one rather than leaving a web shell on a shared disk. The media URL is a single setting, so the disaster recovery plan can point it at another S3-compatible store, Cloudflare R2 ([step 5.1 spec](../specs/phase-1/5.1-wordpress-image.md), Approach).

## What running it showed

<!-- Filled in before publication: measurements from production, the results of drills (steps 7.10, 7.11) and any postmortems (step 8.6) that touch media, each linked. -->

To be written from the measured results once the site has run in production.

## What would change the decision

[ADR 1002](../phase-1-russetleaf-dev/adr/1002-s3-media-not-efs.md) is to be revisited when:

- non-technical editors need to install or update plugins themselves
- the site comes to depend on plugins that must write to `wp-content` and have no S3-compatible alternative
- the site moves away from containers to a traditional server-based setup

[ADR 1042](../phase-1-russetleaf-dev/adr/1042-s3-versioning-lifecycle-and-storage-classes.md) adds one for the storage class: when the data grows to tens of GB or more, Standard-IA for older media and Intelligent-Tiering for large files are reviewed.

## How this was written

This write-up was drafted with AI assistance (Claude), its facts taken from the linked ADRs and specs, which cite the vendor pages they rest on; before publication it is checked against those sources, the code and the vendor pages, and reviewed and approved by the operator ([ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)). It is accurate as of December 29, 2026.

## License

This text is licensed under the GNU General Public License v3.0 or any later version, like all the project's documentation; the RussetLeaf name and logo are reserved ([ADR 1049](../phase-1-russetleaf-dev/adr/1049-licensing.md)).
