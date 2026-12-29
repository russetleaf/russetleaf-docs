# Setup guide: the security organization for the audit log

The procedure that creates Grafana's organization `Security` and its data source `Loki` for Loki's `security` tenant, which holds the Kubernetes audit log and Argo CD's audit events (Phase 1 [step 4.6](../plan.md#step-46-logging-loki--alloy); [ADR 1035](../adr/1035-platform-security.md)). Grafana keeps both in its own database on its volume `monitoring-grafana`, so the procedure runs once when Grafana is first installed, and again only if that volume is lost (the runbook `grafana-security-org-missing.md` in `russetleaf-gitops` gives the same steps). They are created by hand because Grafana cannot provision organizations, and a data source provisioned into an organization that does not exist yet stops Grafana from starting ([step 4.6 spec](../../specs/phase-1/4.6-logging.md#decisions), decision 2).

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

## Before starting

- Step 4.6's Applications synced: Grafana running with its volume, and Loki running in `logging`.
- **Until step 4.7:** Grafana's admin account, user name `admin`, its password in the Bitwarden item `rl-onprem - Grafana admin login`; Grafana at `https://monitoring.russetleaf.dev` behind Cloudflare Access. **From step 4.7 on:** membership of the group `russetleaf-platform-admin@russetleaf.dev`, which signs in through Google as Grafana's server administrator.
- The WireGuard tunnel up and the operator's kubeconfig, for the read-only checks in Part 1.

## Part 1: Check the starting state

1. **Bring up the tunnel and check the cluster, Grafana and its volume:**

    ```bash
    nmcli connection up rl-onprem-vpn
    kubectl config current-context
    kubectl -n monitoring get pvc monitoring-grafana
    kubectl -n monitoring get pods -l app.kubernetes.io/name=grafana -o wide
    kubectl -n monitoring get pods -l app.kubernetes.io/name=grafana \
      -o jsonpath='{.items[*].spec.containers[?(@.name=="grafana")].image}{"\n"}'
    ```

    **Expected:** a line starting `Connection successfully activated (D-Bus active path:`; the context `admin@rl-onprem` (from step 4.7 on, the operator's sign-in context through kubelogin); the claim `monitoring-grafana` `Bound` with capacity `1Gi`; one Grafana pod `Running`, `3/3`, on `rl-onprem-cp03`; the image `docker.io/grafana/grafana:13.4.0-distroless@sha256:c8375d4b…` or the version Renovate has since moved it to, whose labels this guide's paths are checked against. If the context is another cluster's, stop. If the claim is `Pending`, stop: the volume is not ready, and the organization would be lost again.

2. **Sign in to Grafana:** open `https://monitoring.russetleaf.dev` in the browser.
    - **Until step 4.7:** Cloudflare Access asks first for its sign-in (its Google login method, or the one-time PIN sent to the operator's address); then Grafana asks for its user name, `admin`, and the password from the Bitwarden item `rl-onprem - Grafana admin login`.
    - **From step 4.7 on:** Access's sign-in, then Google sign-in with a security key (a YubiKey touch).

    **Expected:** Grafana's home page.

3. **Check that the organization does not exist yet:** **Administration** > **General** > **Organizations**.

    **Expected:** the list shows **Main Org.** and no **Security**. If **Security** is already there, skip to Part 3 to check its data source.

## Part 2: Create the organization and its data source

1. **Create the organization:** on the **Organizations** page, select **+ New org**; enter the name `Security`; select **Create**.

    **Expected:** Grafana creates the organization, makes the signed-in user its administrator, and opens its **Default preferences** page; it may already have switched into **Security**.

2. **Switch to it,** if Grafana has not already: select the user icon in the top right corner, then **Switch organization**, then **Switch to** next to **Security** (or, on the **Profile** page, **Select** next to **Security**).

    **Expected:** **Security** is the current organization (marked **Current** on the **Profile** page).

3. **Create the data source:** **Connections** in the left-side menu > **Add new connection**; type `Loki` in the search bar and select **Loki**; select **Add new data source** in the upper right; then set:
    - **Name** `Loki`;
    - **Connection** > **URL** `http://logging-loki.logging.svc:3100`;
    - **Authentication** > **Custom HTTP headers**: **Header** `X-Scope-OrgID`, **Value** `security`;

    and select **Save & test**.

    **Expected:** a green success message confirming that the data source works (its exact text is recorded here from the screen the first time the guide is followed).

4. **From step 4.7 on, restart Grafana before the checks:** Grafana's `org_mapping` (step 4.7) reads its organizations when Grafana starts, so the group mapping to **Security** applies only after a restart. Before step 4.7 this step is skipped.

    ```bash
    kubectl -n monitoring rollout restart deployment/monitoring-grafana
    kubectl -n monitoring rollout status deployment/monitoring-grafana --timeout=180s
    ```

    **Expected:** `deployment.apps/monitoring-grafana restarted`, then `deployment "monitoring-grafana" successfully rolled out`; signed in again through Google, **Administration** > **General** > **Organizations** lists **Security** with ID `2`.

## Checks

1. **The audit log is in the organization Security:** with the organization **Security** selected, **Explore**, data source **Loki**, the query `{job="kube-audit"}` over the last hour.

    **Expected:** audit events.

2. **It is not in the main organization:** switch to **Main Org.**; **Explore**, data source **Loki** (the `apps` tenant), the same query.

    **Expected:** no results.

3. **It survives a restart:** delete Grafana's pod, wait for the new one, and sign in again:

    ```bash
    old="$(kubectl -n monitoring get pods -l app.kubernetes.io/name=grafana -o jsonpath='{.items[0].metadata.name}')"
    kubectl -n monitoring delete pod "${old}" --wait=true
    kubectl -n monitoring wait --for=condition=Ready pod -l app.kubernetes.io/name=grafana --timeout=180s
    kubectl -n monitoring get pods -l app.kubernetes.io/name=grafana
    echo "old pod: ${old}"
    ```

    **Expected:** `pod "<old name>" deleted` (the command returns once the old pod is gone, which `Recreate` requires before the new one starts); `condition met` for one pod; the pod listed is not the old pod's name, `Running`, `3/3`. In Grafana, signed in again, **Administration** > **General** > **Organizations** still lists **Security**, and check 1 still shows audit events.

## References

- Grafana Labs: ["Configure Grafana"](https://grafana.com/docs/grafana/latest/setup-grafana/configure-grafana/), the database section ("SQLite isn't recommended for production environments"), checked 2026-12-27
- Grafana Labs: ["Organization management"](https://grafana.com/docs/grafana/latest/administration/organization-management/) (**+ New org**, **Create**, the **Default preferences** page), checked 2026-12-27
- Grafana Labs: ["Manage users in an organization"](https://grafana.com/docs/grafana/v13.4/administration/user-management/manage-org-users/) and ["User preferences"](https://grafana.com/docs/grafana/v13.4/administration/user-management/user-preferences/) (**Switch organization**, **Switch to**), checked 2026-12-27
- Grafana Labs: ["Configure the Loki data source"](https://grafana.com/docs/grafana/latest/datasources/loki/configure/) (**Add new connection**, **Custom HTTP headers**, **Save & test**), checked 2026-12-27
