# Setup guide: the security organization for the audit log

The procedure that creates Grafana's organization `Security` and its data source `Loki` for Loki's `security` tenant, which holds the Kubernetes audit log and Argo CD's audit events (Phase 1 [step 4.6](../plan.md#step-46-logging-loki--alloy); [ADR 1035](../adr/1035-platform-security.md)). Grafana keeps both in its own database on its volume `monitoring-grafana`, so the procedure runs once when Grafana is first installed, and again only if that volume is lost (the runbook `grafana-security-org-missing.md` in `russetleaf-gitops` gives the same steps). They are created by hand because Grafana cannot provision organizations, and a data source provisioned into an organization that does not exist yet stops Grafana from starting ([step 4.6 spec](../../specs/phase-1/4.6-logging.md#decisions), decision 2).

**Note:** the click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

## Before starting

- Step 4.6's Applications synced: Grafana running with its volume, and Loki running in `logging`.
- **Until step 4.7:** Grafana's admin account, user name `admin`, its password in the Bitwarden item `rl-onprem - Grafana admin login`; Grafana at `https://monitoring.russetleaf.dev` behind Cloudflare Access. **From step 4.7 on:** membership of the group `russetleaf-platform-admin@russetleaf.dev`, which signs in through Google as Grafana's server administrator.
- The WireGuard tunnel up and the operator's kubeconfig, for the read-only checks in Part 1.

## Part 1: Check the starting state

1. **Bring up the tunnel and check Grafana and its volume:**

    ```bash
    nmcli connection up rl-onprem-vpn
    kubectl -n monitoring get pvc monitoring-grafana
    kubectl -n monitoring get pods -l app.kubernetes.io/name=grafana -o wide
    ```

    **Expected:** `Connection successfully activated`; the claim `monitoring-grafana` `Bound` with capacity `1Gi`; one Grafana pod `Running` (`3/3` or as many containers as the chart gives) on `rl-onprem-cp03`. If the claim is `Pending`, stop: the volume is not ready, and the organization would be lost again.

2. **Sign in to Grafana:** open `https://monitoring.russetleaf.dev` in the browser.
    - **Until step 4.7:** Cloudflare Access asks first for its sign-in (its Google login method, or the one-time PIN sent to the operator's address); then Grafana asks for its user name, `admin`, and the password from the Bitwarden item `rl-onprem - Grafana admin login`.
    - **From step 4.7 on:** Access's sign-in, then Google sign-in with a security key (a YubiKey touch).

    **Expected:** Grafana's home page.

3. **Check that the organization does not exist yet:** **Administration** > **General** > **Organizations**.

    **Expected:** the list shows **Main Org.** and no **Security**. If **Security** is already there, skip to Part 3 to check its data source.

## Part 2: Create the organization and its data source

1. **Create the organization:** on the **Organizations** page, select **New org**; **Org. name** `Security`; select **Create**.

    **Expected:** Grafana opens the new organization's settings page, with the name `Security`.

2. **Switch to it:** select the organization switcher at the top of the menu, then **Security**.

    **Expected:** the switcher shows **Security**.

3. **Create the data source:** **Connections** > **Data sources** > **Add new data source**; select **Loki**; then set:
    - **Name** `Loki`;
    - **Connection** > **URL** `http://logging-loki.logging.svc:3100`;
    - **HTTP headers** > **Add header**: **Header** `X-Scope-OrgID`, **Value** `security`;

    and select **Save & test**.

    **Expected:** "Data source successfully connected."

## Checks

1. **The audit log is in the organization Security:** with the organization **Security** selected, **Explore**, data source **Loki**, the query `{job="kube-audit"}` over the last hour.

    **Expected:** audit events.

2. **It is not in the main organization:** switch to **Main Org.**; **Explore**, data source **Loki** (the `apps` tenant), the same query.

    **Expected:** no results.

3. **It survives a restart:** delete Grafana's pod, wait for the new one, and sign in again:

    ```bash
    kubectl -n monitoring delete pod -l app.kubernetes.io/name=grafana
    kubectl -n monitoring rollout status deployment/monitoring-grafana --timeout=180s
    ```

    **Expected:** `deployment "monitoring-grafana" successfully rolled out`; in Grafana, the organization switcher still lists **Security**, and check 1 still shows audit events.

## References

- Grafana Labs: ["Configure Grafana"](https://grafana.com/docs/grafana/latest/setup-grafana/configure-grafana/), the database section ("SQLite isn't recommended for production environments"), checked 2026-12-27
