# ADR 1042: S3 versioning, lifecycle rules and storage classes

- **Status:** Accepted
- **Date:** 2026-11-03
- **Applies to:** every S3 bucket in `russetleaf-infra` (the shared `s3-*` modules, `envs/security`, `envs/dr`, `envs/onprem`, `envs/aws-edge`)
- **Phase:** 1. Phase 2 applies it to the MLflow and DVC buckets; Phase 3 applies it to aws.russetleaf.dev's buckets.

> **Update (2026-12-09, [step 2.1b spec](../../specs/phase-1/2.1b-organization-security-services.md#decisions)):** "AWS Config does not support the delivery channel to an Amazon S3 bucket where object lock is enabled with default retention enabled" ([AWS: "Working with the Delivery Channel"](https://docs.aws.amazon.com/config/latest/developerguide/manage-delivery-channel.html)), so the Config bucket in Log Archive has no Object Lock: the rule refuses only default retention, but Object Lock without it adds nothing, since Config sets no retention on what it writes (the step 2.1b spec, decision 1); and in a versioned bucket, expiring the current version only adds a delete marker, so the Log Archive rules also remove expired delete markers.

> **Update (2026-12-23, [step 2.3 spec](../../specs/phase-1/2.3-aws-and-cloudflare-resources.md#decisions), decision 6):** the Loki and Tempo buckets have no expiry rule, only the rule that aborts incomplete multipart uploads: Grafana says "A blanket 'delete everything older than N days' rule will eventually remove objects that Loki must keep, which corrupts the store", and Loki's `security` tenant keeps 90 days ([ADR 1058](1058-security-detections-as-code.md)). Loki's compactor and Tempo's block retention delete what their retention ends.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** the Log Archive's transition to Glacier Instant Retrieval moves only objects of 128 KB or more; smaller ones, which include many CloudTrail and Config files, stay in S3 Standard until they expire (the operator's decision, 1042: A). Since September 2024, "Amazon S3 applies a default behavior to S3 Lifecycle configurations that prevents objects smaller than 128 KB from being transitioned to any storage class", and AWS advises against overriding it with an object size filter: "We don't recommend transitioning objects less than 128 KB because you are charged a transition request for each object. This means, for smaller objects, the transition costs can outweigh the storage savings" ([AWS: "Transitioning objects using Amazon S3 Lifecycle"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-transition-general-considerations.html)). Glacier Instant Retrieval also has a minimum billable object size of 128 KB ([AWS: "Understanding and managing Amazon S3 storage classes"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-class-intro.html), the comparison table). The rules keep S3's default, with no size filter; no infrastructure changes.

## Context

The buckets had versioning where it mattered and lifecycle rules that delete short-lived data, but no rule ever moved data to a cheaper storage class, and some buckets had no lifecycle rule at all: old versions of media files were kept forever, and the one-year audit-log archive stayed in S3 Standard. Cheaper classes are not free, though. Standard-IA and Glacier Instant Retrieval charge for at least 30 and 90 days of storage, Glacier Flexible Retrieval for 90 days and Deep Archive for 180, and Intelligent-Tiering does not tier objects under 128 KB. Moving data that is deleted soon, or that is small, can cost more than leaving it in Standard. (Minimum durations and sizes are from AWS's documentation at the time of writing; confirm them when building.)

## Decision

- **Versioning** on every bucket whose data cannot be rebuilt: OpenTofu state, media, database backups, the Log Archive and Backup account buckets (Object Lock requires it), and the MLflow and DVC buckets. **Not** on buckets of short-lived, rebuildable data: Loki logs, Tempo traces, the offline page (kept in Git) and, in Phase 2, the model mirror bucket (refilled from the MLflow registry).
- **Every versioned bucket expires old versions**, so versioning protects against mistakes without keeping every overwrite forever:

| Bucket | Current objects | Old (noncurrent) versions | Storage class |
|---|---|---|---|
| OpenTofu state | Kept | Deleted after 90 days | Standard |
| Media (both sites) | Kept | Deleted after **90 days** | Standard |
| Database backups | Deleted after 30 days, when each becomes a noncurrent version | Deleted after 30 days, so a dump is kept about 60 days in all | Standard |
| Backup account copies (Object Lock, 30 days) | Deleted after **35 days** (after the lock ends) | Deleted after 1 day, once unlocked | Standard |
| Backup account monthly copies (Object Lock, 365 days; [ADR 1018](1018-disaster-recovery.md)) | Deleted after **366 days** (after the lock ends) | Deleted after 1 day, once unlocked | **Glacier Instant Retrieval** from the start |
| Log Archive (CloudTrail, Config, Kubernetes audit logs, VPC flow logs, Route 53 Resolver query logs; Object Lock where the writing service supports it, not on Config's bucket) | **Glacier Instant Retrieval after 30 days** (objects of 128 KB or more); deleted after **1 year** (CloudTrail kept longer only if a requirement appears) | Deleted after 1 day, once unlocked; expired delete markers removed | Standard, then **Glacier Instant Retrieval** for objects of 128 KB or more |
| MLflow artifacts and DVC data | Kept | Deleted after 30 days | Standard |
| Loki and Tempo | Deleted by Loki's compactor and Tempo's block retention when their retention ends (Tempo 3 days; Loki 7, its `security` tenant 90); no expiry rule | n/a | Standard |

- **Every bucket** also has a rule **aborting incomplete multipart uploads after 7 days**, so the parts of failed large uploads (backups, model files, datasets) are not billed indefinitely.
- **Glacier Instant Retrieval for the Log Archive only:** the logs are kept a year and rarely read, but must stay readable at once for investigations and Athena queries, which the Flexible Retrieval and Deep Archive classes do not allow without a restore. Lifecycle transitions work on Object Lock objects and do not shorten their retention.
- **Glacier Instant Retrieval for the monthly copies too:** they are kept a year and almost never read, well past the 90-day minimum, and stay readable at once when a restore is needed.
- **No Glacier where it costs more:** the daily backups and their copies live 30–35 days, less than Glacier's 90-day minimum; media is small, frequently served through the CDN, and mostly under Intelligent-Tiering's 128 KB threshold; logs, traces and ML data are deleted quickly or used actively.
- **In the modules:** the `s3-*` modules take the retention periods as inputs with these defaults; Checkov's S3 checks (versioning and lifecycle configuration) run in CI.

## Alternatives considered

- **Intelligent-Tiering everywhere:** convenient, but adds a per-object monitoring charge and does nothing for small objects; the access patterns here are known, so explicit rules are clearer.
- **Glacier Deep Archive for the Log Archive:** the cheapest storage, but restores take hours and the 180-day minimum applies; the one-year archive is small, so the saving over Instant Retrieval is pennies.
- **Standard-IA for backups:** the 30-day minimum equals their whole life, so there is no saving, only retrieval charges on restore.
- **Keeping old versions forever:** simplest, but costs grow with every overwrite and deleted data is never really gone, which matters for privacy ([ADR 1036](1036-compliance-frameworks-and-privacy.md)).

## Consequences

- Storage costs stay flat as data accumulates; at this data size the saving is cents a month, but the rules show deliberate choices of storage class.
- Deleted media can be recovered for 90 days, not indefinitely.
- Reading Log Archive objects that have moved to Glacier Instant Retrieval costs a small retrieval charge per GB.
- Small Log Archive objects (under 128 KB, which include many CloudTrail and Config files) stay in S3 Standard for their year, at a cost of cents a month. Forcing them into Glacier Instant Retrieval with an object size filter would cost more, not less: each would be billed as 128 KB, its minimum billable object size, and each transition is charged as a request. The rules therefore have no size filter, and adding one is not a fix.

## When to revisit

- Data grows to tens of GB or more: review Standard-IA for older media and Intelligent-Tiering for large files.
- A compliance requirement asks for longer log retention: extend the Log Archive rule, moving older logs to Deep Archive.

## Open items

- Phase 1 step 2.1b: the Log Archive rules; step 2.1: the state bucket rules; step 2.3: the russetleaf.dev bucket rules; step 2.5: the Backup account rules.
- Phase 2 step 4.4: the MLflow and DVC bucket rules.
- Phase 3 step 1.2: the aws.russetleaf.dev bucket rules.

## References

- AWS: ["Understanding and managing Amazon S3 storage classes"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-class-intro.html) (minimum storage durations: Standard-IA 30 days, Glacier Instant Retrieval and Glacier Flexible Retrieval 90, Deep Archive 180; minimum billable object size of 128 KB for Standard-IA and Glacier Instant Retrieval; Intelligent-Tiering does not monitor objects under 128 KB; Flexible Retrieval and Deep Archive objects must be restored before they are read), checked 2026-12-27
- AWS: ["Transitioning objects using Amazon S3 Lifecycle"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-transition-general-considerations.html) (since September 2024, objects smaller than 128 KB are not transitioned by default, and "We don't recommend transitioning objects less than 128 KB because you are charged a transition request for each object"; a transition before the minimum duration is charged for the rest of it), checked 2026-12-27
- AWS: ["Object Lock considerations"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock-managing.html) ("Object Lock is maintained regardless of which storage class the object resides in and throughout S3 Lifecycle transitions between storage classes"), checked 2026-12-27
- AWS: ["Examples of S3 Lifecycle configurations"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-configuration-examples.html) (expiring a current version adds a delete marker; `ExpiredObjectDeleteMarker` removes expired delete markers), checked 2026-12-27
- AWS: ["Configuring a bucket lifecycle configuration to delete incomplete multipart uploads"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/mpu-abort-incomplete-mpu-lifecycle-config.html) (`AbortIncompleteMultipartUpload`), checked 2026-12-27
- AWS: ["Working with the Delivery Channel"](https://docs.aws.amazon.com/config/latest/developerguide/manage-delivery-channel.html) ("AWS Config does not support the delivery channel to an Amazon S3 bucket where object lock is enabled with default retention enabled"), checked 2026-12-27
- AWS: ["S3 Pricing"](https://aws.amazon.com/s3/pricing/) (S3 Standard $0.023, Standard-IA $0.0125 and Glacier Instant Retrieval $0.004 per GB-month in US East (N. Virginia), read from AWS's Price List API offer file for the Region), checked 2026-12-27
- Grafana Labs: ["Log retention"](https://grafana.com/docs/loki/latest/operations/storage/retention/) (a blanket age-based lifecycle rule "will eventually remove objects that Loki must keep, which corrupts the store"), checked 2026-12-27
