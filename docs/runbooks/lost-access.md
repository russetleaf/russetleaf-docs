# Runbook: sign-in to the cluster is lost

> [!WARNING]
> **Drafted on 2026-12-28, as a preparation of step 4.7, and not yet rehearsed.** The verifier checked its commands on 2027-01-02 against the vendors' pages (`talosctl` v1.14, `kubectl` v1.37, the Bitwarden CLI, Grafana, `curl`, `nmcli`, `mktemp` and `shred`) and found none to correct. Still open, and recorded here at the first rehearsal: the layout of `kubectl auth whoami`'s output and the admin user's exact name (Fix 2), the output of the External Secrets `kubectl get` (Fix 2) and Grafana's message after the password reset (Fix 4). None of the commands has been run against the cluster for this runbook. Its first rehearsal is step 4.7's acceptance test, with Dex scaled to zero; until then it is not relied on. Tools change their commands without notice: where a command's output differs, follow what the tool shows and fix this runbook to match.

- **Alert:** none (a runbook for a situation); `KubeBreakGlassAdminUsed` fires when the admin kubeconfig is used, and `TalosAdminRoleUsed` when the `os:admin` talosconfig is
- **Severity:** set by the incident it serves (see [Impact](#impact))
- **Components:** Dex at `login.russetleaf.dev`, Google sign-in, Cloudflare Access, the break-glass kubeconfig and the `os:admin` talosconfig
- **Related decisions:** [ADR 1033](../phase-1-russetleaf-dev/adr/1033-identity-and-access.md), [ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md); the [step 4.7 spec](../specs/phase-1/4.7-cluster-access.md)

## Summary

People reach the cluster, Argo CD and Grafana only through Google sign-in, by way of Cloudflare Access and Dex ([step 4.7 spec](../specs/phase-1/4.7-cluster-access.md)). When any of the three is down, those sign-ins fail. The cluster keeps running and syncing, and alerts still reach Slack, so most outages are waited out or fixed from Git. **Break-glass**, the Talos-generated admin kubeconfig and the `os:admin` talosconfig kept in Bitwarden and the break-glass kit, is for the few cases that need the cluster before sign-in returns. Every use of the admin kubeconfig fires `KubeBreakGlassAdminUsed` in `#rl-security` and `#rl-critical`, and every use of the `os:admin` talosconfig fires `TalosAdminRoleUsed` in `#rl-security` (once per node it reaches; [step 4.7 spec](../specs/phase-1/4.7-cluster-access.md#decisions), decision 12B); both are expected and acknowledged in the incident thread.

## Symptoms

| What is down | kubectl (kubelogin) | Argo CD | Grafana | Still works |
|---|---|---|---|---|
| **Dex** (pods down, or its Secrets missing) | A new sign-in fails; a token already issued works until it expires, within the hour | Sign-in fails | Sign-in fails | Argo CD's automated syncs, alerts to Slack, the daily `os:reader` talosconfig, the site |
| **Google sign-in** (an outage, or the account locked) | As for Dex, at Google's page | As for Dex | As for Dex | The same |
| **Cloudflare Access** (or the tunnel) | `login.russetleaf.dev` does not load; the API server cannot fetch Dex's keys, so no new token is accepted | Unreachable at `deploy.russetleaf.dev` too | Unreachable at `monitoring.russetleaf.dev` too | The same, except the site if the tunnel is down ([`TunnelDown`](https://github.com/russetleaf/russetleaf-gitops/blob/main/docs/runbooks/TunnelDown.md)) |
| **Workspace groups** (the daily account removed from `russetleaf-operator@russetleaf.dev`) | Dex refuses the sign-in: not in any of the required groups | As for kubectl | Grafana refuses it (no role) | The same |

## Impact

Lost sign-in alone is a **SEV3**: nothing users see is broken. It becomes the incident it blocks when an outage or an attack needs the cluster before sign-in returns: use the severity of that incident (SEV1 or SEV2 in `incident-response.md` in `russetleaf-gitops`).

**Break-glass is justified only** when a SEV1 or SEV2 needs a change to, or a read of, the cluster that cannot wait for sign-in and cannot be made through Git and Argo CD's automated sync, or when restoring sign-in itself needs the cluster (Dex's pods, its Secrets, the API server's authentication). It is not used to save time on routine work.

## Checks

Commands run from the workstation with the WireGuard tunnel up (`nmcli connection up rl-onprem-vpn`).

1. **Open the incident thread first,** in `#rl-critical`: the time, what fails, and that this runbook is in use, so `KubeBreakGlassAdminUsed` has a thread to be acknowledged in.
2. **Which layer is down** (no credentials needed):

    ```bash
    curl -s -o /dev/null -w 'discovery %{http_code}\n' https://login.russetleaf.dev/.well-known/openid-configuration
    curl -s -o /dev/null -w 'keys %{http_code}\n' https://login.russetleaf.dev/keys
    talosctl -n 10.10.0.11 -e 10.10.0.11 logs kubelet --tail 1 >/dev/null && echo "Talos API answers (os:reader)"
    ```

    **Expected,** when Dex and Access are up: `discovery 200`, `keys 200` and `Talos API answers (os:reader)`. `os:reader` may read the kubelet's log: Talos's [RBAC page](https://docs.siderolabs.com/talos/v1.14/security/rbac) lists no methods, but Talos v1.14.8's role table grants `/machine.MachineService/Logs`, the method `talosctl logs` calls, to `os:reader` ([`machined.go`, line 89](https://github.com/siderolabs/talos/blob/v1.14.8/internal/app/machined/pkg/system/services/machined.go#L89); [step 4.7 spec](../specs/phase-1/4.7-cluster-access.md#context)); the first rehearsal confirms it on the cluster. A `502` or `530` points to Dex or the tunnel; a timeout to Cloudflare. Then read Cloudflare's status page (`https://www.cloudflarestatus.com`) and Google Workspace's (`https://www.google.com/appsstatus`).
3. **Dex's state,** with the daily `os:reader` talosconfig, which needs no sign-in: `talosctl` cannot read Kubernetes objects, so a look at Dex's pods needs either a token still valid (`kubectl -n dex get pods,externalsecrets`, which the operator role may read) or break-glass (Fix 2).

## Likely causes

- Dex's pods crashing: a configuration change (the values in `platform/dex/overlays/onprem/values.yaml` in `russetleaf-gitops`), or its Secrets not synced (External Secrets' AWS key expired or rotated).
- A Google or Cloudflare outage.
- The daily account's group membership changed, or its Google sign-in locked.
- The tunnel down (cloudflared).

## Fixes

1. **Wait, or fix from Git** (risk low, reversible, Git change): a Google or Cloudflare outage is waited out; a bad Dex change is reverted by a pull request, which Argo CD's automated sync applies without anyone signing in. Merging needs GitHub, whose sign-in does not depend on Dex.
2. **Use the break-glass kubeconfig** (risk high: full control of the cluster with a credential that cannot be revoked; command). Read it from Bitwarden into memory, use it in this terminal only, and delete it after. Check first whether Bitwarden is unlocked:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    [ "$(bw status | jq -r .status)" = unlocked ] && echo "Bitwarden unlocked" || echo "Bitwarden LOCKED"
    ```

    The `export` names a folder, not a file: Bitwarden's [CLI help page](https://bitwarden.com/help/cli/) (under "Log in to multiple accounts") describes the variable as "pointing to the location of a bw configuration file", but its own examples, and the CLI's source ([`service-container.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/service-container/service-container.ts), read on `main` on 2027-01-02), use it as the folder that holds that file, in place of the default `~/.config/Bitwarden CLI`.

    Only if it prints `Bitwarden LOCKED`, unlock it, in a block of its own (`bw unlock` asks for `Master password`: the Bitwarden master password of the project's account, typed from memory):

    ```bash
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    umask 077
    bg_dir="$(mktemp -d -p /dev/shm)"
    bw sync >/dev/null
    bw get notes 'rl-onprem - break-glass kubeconfig' > "${bg_dir}/kubeconfig" && [ -s "${bg_dir}/kubeconfig" ] && echo "Kubeconfig read"
    export KUBECONFIG="${bg_dir}/kubeconfig"
    kubectl auth whoami
    ```

    **Expected:** `Kubeconfig read`, then the admin identity and the group `system:masters` (the layout of `kubectl auth whoami`'s output, and the admin user's exact name, are not documented; the first rehearsal records them here); `KubeBreakGlassAdminUsed` fires within a few minutes, and is acknowledged in the thread. If Bitwarden is unreachable, the kit's printed and encrypted copies serve instead (the [break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md)). The `export` lasts only in this terminal; run the commands the fix needs here, such as:
    - Dex: `kubectl -n dex get pods,externalsecrets`, `kubectl -n dex logs deployment/dex --tail 50`, and `kubectl -n dex rollout restart deployment/dex`;
    - External Secrets: `kubectl -n external-secrets get clustersecretstore external-secrets-aws` (its output is not checked against External Secrets' documentation; the first rehearsal records it here); its key is replaced by the credential leak runbook's fix for it.
3. **Use the `os:admin` talosconfig** (risk high, command), only for a change to the nodes (the API server's authentication config, a reboot): in the same terminal,

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw get notes 'rl-onprem - talosconfig' > "${bg_dir}/talosconfig" && [ -s "${bg_dir}/talosconfig" ] && echo "Talosconfig read"
    export TALOSCONFIG="${bg_dir}/talosconfig"
    talosctl -n 10.10.0.11 -e 10.10.0.11 version --short
    ```

    **Expected:** `Talosconfig read`, then the client's and the node's Talos versions; `TalosAdminRoleUsed` fires in `#rl-security` within about five minutes, naming `rl-onprem-cp01` and the workstation's address, and is acknowledged in the thread. If it does not fire, check `TalosLogsMissing` and the Talos alert's runbook (`TalosAdminRoleUsed.md` in `russetleaf-gitops`).
4. **Reach Grafana without Dex** (risk medium, reversible, Git change): a pull request to `russetleaf-gitops` that sets `disable_login_form: false` under `grafana.grafana.ini.auth` in `platform/monitoring/overlays/onprem/values.yaml` (checked on 2027-01-02 against the pinned chart `kube-prometheus-stack` 96.7.0, which passes its `grafana` values to the Grafana chart 15.4.0, whose [`_config.tpl`](https://github.com/grafana-community/helm-charts/blob/grafana-15.4.0/charts/grafana/templates/_config.tpl) writes each map under `grafana.ini` as a section of `grafana.ini`, here `[auth]`); once Argo CD has synced it and Grafana has restarted, open `https://monitoring.russetleaf.dev/login?disableAutoLogin=true` (auto-login would still send the browser to Dex) and sign in as `admin` with the password from the Bitwarden item `rl-onprem - Grafana admin login`. If Grafana refuses it because its database holds another password, reset it from the Secret with the break-glass kubeconfig of Fix 2:

    ```bash
    kubectl -n monitoring get secret monitoring-grafana-admin -o jsonpath='{.data.admin-password}' | base64 -d \
      | kubectl -n monitoring exec -i deployment/monitoring-grafana -c grafana -- grafana cli --homepath /usr/share/grafana admin reset-admin-password --password-from-stdin
    ```

    **Expected:** Grafana's message that the admin password was changed (the command was confirmed to run in the `13.4.0-distroless` image, step 4.7 spec); the exact text is recorded here at the first rehearsal. The pull request is reverted once Dex is back.

## After use

1. **Restore sign-in,** and check it: `kubectl auth whoami` with the daily kubeconfig shows `oidc:<name>@russetleaf.dev` and the group `oidc:russetleaf-operator@russetleaf.dev`.
2. **Delete the copies** in the terminal that used them, and check nothing is left:

    ```bash
    shred -u "${bg_dir}"/* && rmdir "${bg_dir}"
    unset KUBECONFIG TALOSCONFIG bg_dir
    ls /dev/shm
    ```

    **Expected:** no `tmp.*` folder of this run in `/dev/shm`.
3. **Revert Fix 4's pull request,** if it was made, so the login form is off again.
4. **Return the kit,** if its copies were used: re-seal it as the [break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md) describes.
5. **Rotate the credentials** through the CA rotation runbook (step 7.2, `docs/runbooks/rotate-cluster-ca.md`, planned) **if they left the kit's control**: a copy written anywhere but `/dev/shm` on the workstation, shown on a shared screen, sent anywhere, or a kit found opened. Until that runbook exists, follow the credential leak runbook's row for them ([credential leak runbook](credential-leak.md)).
6. **Close the thread:** every `KubeBreakGlassAdminUsed` and `TalosAdminRoleUsed` acknowledged, what was done with the credentials and why, and a postmortem if the incident needs one.

## Rehearsal

Step 4.7's acceptance test: with Dex scaled to zero (`kubectl -n dex scale deployment/dex --replicas=0`, as platform-admin, after Argo CD's automated sync for the `dex` Application is paused for the test), the operator follows Checks, Fix 2, Fix 3's read-only `talosctl version` and After use; `KubeBreakGlassAdminUsed` fires in `#rl-security` and `#rl-critical`, and `TalosAdminRoleUsed` in `#rl-security` (the test of the Talos alert, decision 12B; a Renovate pull request that upgrades Talos repeats this part, since the alert reads a line format from Talos's code, not its documentation); then Dex is scaled back by resuming the sync. Afterwards, every six months with the break-glass kit check ([runbook index](../runbooks.md)).

## Related

[ADR 1033](../phase-1-russetleaf-dev/adr/1033-identity-and-access.md); `KubeBreakGlassAdminUsed.md`, `TalosAdminRoleUsed.md` and `TalosLogsMissing.md` in `russetleaf-gitops`; the [credential leak runbook](credential-leak.md); the [break-glass kit compromise runbook](break-glass-kit-compromise.md).
