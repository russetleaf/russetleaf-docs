# Runbook: the agent push credential may be stolen or misused

> [!NOTE]
> The click paths in this runbook come from GitHub's documentation, checked on the dates in [References](#references). Providers change their consoles without notice, and their own documentation can lag behind the console. Where the screen differs, follow what the screen shows, and correct this runbook afterwards.

## Summary

The **agent push credential** is the private key of the GitHub App `russetleaf-agent-push`, kept in the workstation's GNOME keyring, with which `rl-agent-push` mints a token for each push of a background agent's `agent/` branch, and `main` in `russetleaf-agent-state` ([agent push credential spec](../specs/phase-1/agent-push-credential.md); [agent push app setup guide](../phase-1-russetleaf-dev/setup/agent-push-app.md)). Whoever reads the key can mint tokens until the key is deleted on GitHub; each token reaches what the App's permissions (Contents write and Metadata read, on five repositories) and the rulesets (`agent/` branches only, with no force push, deletion, tag or merge into `main`) leave open.

This runbook answers decision 6 of the spec (answered A by the operator on 2026-12-29) and NIST SP 800-53 IA-5 d., "Establishing and implementing administrative procedures for initial authenticator distribution, for lost or compromised or damaged authenticators, and for revoking authenticators;". Its rule is the [credential leak runbook](credential-leak.md)'s: **revoke first, then investigate.** The order is: suspend the installation, which blocks every token at once; replace the key; list the App's pushes and remove what it should not have pushed; then reinstate.

## Symptoms

- **The daily audit posts to `#rl-security`:** `rl-agent-push-audit` (`tools/agent_push_audit.py`, run by the user timer `rl-agent-push-audit.timer` at 06:00 New York time) found, among the App's activity since its last run, a push outside `agent/**/*` (outside `main` too, in `russetleaf-agent-state`), a deletion, a force push, or a push missing from the local push log `~/.local/state/russetleaf/agent-push.log`.
- **The audit's healthchecks.io check alerts in `#rl-critical`:** the audit stopped running, or ran and could not check a repository (it pings its check's `/fail` address). On its own this is not a leak: the workstation may have been off, or the keyring locked. Find the cause with `journalctl --user -u rl-agent-push-audit.service -n 50`; a stopped audit on a workstation that may be compromised is a symptom.
- **A branch, commit or pull request no agent made,** in the activity view of a repository, by `russetleaf-agent-push[bot]`.
- **The workstation is lost, stolen or may be compromised:** the key is then treated as leaked, with every other credential on the workstation ([credential leak runbook](credential-leak.md)).
- **An agent reports a push outside its task,** or a coding agent read the keyring item or changed the installed `~/.local/bin/rl-agent-push` (the guard hook refuses both).

`rl-agent-push` exiting 3 ("the token was NOT revoked") is not a symptom by itself: the token stays valid until it expires, at most an hour, and reaches only what the rulesets leave open. Several in a row, with no network fault to explain them, are worth this runbook's checks.

## Impact

SEV2, as the credential leak runbook's [impact table](credential-leak.md#impact) sets for a credential that can change code. While the key is usable, it can push commits, signed or not, to new or existing `agent/` branches in `russetleaf-agent-state`, `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra` and `russetleaf-wordpress`, and to `main` in `russetleaf-agent-state`, whose history the rulesets keep from being rewritten or deleted. Unsigned commits are refused on `agent/` branches by `agent-branch-rules`. A branch pushed this way can be opened as a pull request, which reaches `main` only through the operator's merge after its checks pass. No workflow runs from a push to an `agent/` branch, since every workflow that runs on `push` is limited to `main`, and the App has no **Workflows** permission (spec, decision 2).

While the installation is suspended, background agents cannot push: their commits stay local, and agents push over SSH again only with the operator's security key. Nothing else stops.

## Checks

Read-only. Run them in one terminal on the workstation, with the GitHub CLI signed in as the operator (`gh auth status` shows the account), in the order given.

1. **Record the start:** the date and time the symptom was seen, what it was (the audit's message, the alert, the branch), and every action from now on with its time. Keep the record in a file on the workstation, not in a Slack channel.

2. **List the App's activity in each repository,** with the operator's own GitHub sign-in, for the last week, and the local push log beside it. Each repository's activity view is also on the web, at `https://github.com/russetleaf/<repository>/activity`, filtered with its **All users** menu ("To filter by user, select the **All users** dropdown menu, then click a username", [using the activity view](https://docs.github.com/en/repositories/viewing-activity-and-data-for-your-repository/using-the-activity-view-to-see-changes-to-a-repository)):

    ```bash
    for repo in russetleaf-agent-state russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      echo "== ${repo}"
      gh api --paginate "repos/russetleaf/${repo}/activity?time_period=week&per_page=100" \
        --jq '.[] | select(.actor.login == "russetleaf-agent-push[bot]") | [.timestamp, .activity_type, .ref, .after[0:12]] | @tsv'
    done
    echo "== push log, last 30 lines"
    tail -n 30 ~/.local/state/russetleaf/agent-push.log 2>/dev/null || echo "no push log"
    ```

    **Expected:** under each repository, one line per entry by the App (time in UTC, the kind of activity, the ref and the commit's first 12 characters), and the push log's last lines (time in UTC, repository, branch, commit, result). Every `push` or `branch_creation` line under a repository has a log line with the same repository, branch and commit, and the result `pushed`; every ref is `refs/heads/agent/...`, or `refs/heads/main` under `russetleaf-agent-state`; no line is `force_push` or `branch_deletion`. For a period before the last week, change `time_period=week` to `month` or `quarter`.

3. **Decide:**
    - **Everything matches,** and the symptom has another cause (a log line lost because the workstation stopped in the middle of a push, for example): record the explanation, and stop here.
    - **Anything does not match,** or the workstation may be compromised: go on with [Fixes](#fixes) at once, before looking further.

## Fixes

### Part 1: Suspend the installation

Suspending blocks every token the App has minted or could mint: once suspended, "the GitHub App cannot access resources owned by that installation account" ([suspending a GitHub App installation](https://docs.github.com/en/apps/maintaining-github-apps/suspending-a-github-app-installation)). The App, its key and its installation's settings stay as they are, so reinstating needs no new setup.

1. **Stop the agents,** so none tries to push while the App is suspended: in the coding agent's session, send `stop agents`. **Expected:** the session reports every background agent stopped, with its work committed.
2. **Open the installation's settings:** on `https://github.com`, in the top right corner, click the profile picture, then **Your organizations**; next to `russetleaf`, click **Settings**; in the sidebar, under **Third-party Access**, click **GitHub Apps**; next to `russetleaf-agent-push`, click **Configure** ([reviewing and modifying installed GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps)). If GitHub asks to confirm access (its **sudo mode**), choose the security key and touch a YubiKey (no PIN); if it asks for the account's password instead, it is in the Bitwarden item `GitHub personal - operator login`. **Expected:** the installation's page, listing the five repositories under **Only select repositories**. <!-- style: allow -->
3. **Suspend it:** click **Suspend**. A confirmation dialog follows, which GitHub's pages do not document: read it, check that it names `russetleaf-agent-push` and `russetleaf`, and click its button that suspends; record the button's label in this step at the first rehearsal. **Expected:** the page shows **Unsuspend** in place of **Suspend** ("If the GitHub App was previously suspended, you can unsuspend the app by clicking **Unsuspend**").
4. **Check that the App is refused,** from the shared clone of `russetleaf-docs`, which `rl-agent-push --check` mints a token for and revokes at once, pushing nothing:

    ```bash
    (cd ~/GitHub/russetleaf-docs && rl-agent-push --check); echo "exit $?"
    ```

    **Expected:** `rl-agent-push: GitHub refused the token: HTTP 403` followed by GitHub's message, then `exit 1`. GitHub's pages do not document the status for a suspended installation, so record the status and message here at the first rehearsal. `rl-agent-push: minted a token` instead means the installation is not suspended: repeat step 3.

While the installation is suspended, the daily audit cannot mint its read-only tokens either: its next run posts the error to `#rl-security`, and its healthchecks.io check alerts in `#rl-critical`. Both are expected until Part 4; note them in the record.

### Part 2: Replace the key

GitHub refuses to delete an App's only key: "you must regenerate a new key before you can delete the existing key" ([managing private keys for GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps)). **If the workstation itself may be compromised, skip this part:** a new key stored on it would be exposed again. Delete every key of the App on its **Key pairs** page except one (step 6 below), leave the installation suspended, and replace the key on the rebuilt workstation ([disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md)), with Parts 3, 5 and 6 of the [agent push app setup guide](../phase-1-russetleaf-dev/setup/agent-push-app.md) and the old keys deleted then.

1. **Open the App's key pairs:** on `https://github.com`, click the profile picture, then **Your organizations**, then **Settings** to the right of `russetleaf`; in the left sidebar, click **Developer settings**, then **GitHub Apps**, then **Edit** next to `russetleaf-agent-push`; in the left sidebar, click **Credentials**, then **Key pairs**. **Expected:** the list of the App's keys, each with its SHA256 fingerprint. Note each fingerprint now: these are the old keys. <!-- style: allow -->
2. **Generate the new key:** click **New key**. **Expected:** the browser downloads `russetleaf-agent-push.<date>.private-key.pem` to `~/Downloads`, and the list shows one more key, with a fingerprint not among those noted.
3. **Remove the old keyring item, and store the new key** with the App ID and the installation ID as its attributes, read from GitHub's API in the same block. If the login keyring is locked, GNOME asks for the password of the keyring, which is the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`; otherwise nothing prompts:

    ```bash
    secret-tool clear service russetleaf-agent-push kind private-key
    pem="$(ls -t ~/Downloads/russetleaf-agent-push.*.private-key.pem 2>/dev/null | head -n 1)"
    aid="$(gh api apps/russetleaf-agent-push --jq .id 2>/dev/null)"
    iid="$(gh api orgs/russetleaf/installations --jq '.installations[] | select(.app_slug == "russetleaf-agent-push") | .id' 2>/dev/null)"
    [ -n "${pem}" ] && [[ "${aid}" =~ ^[0-9]+$ ]] && [[ "${iid}" =~ ^[0-9]+$ ]] \
      && secret-tool store --label='GitHub russetleaf-agent-push - app private key' \
        service russetleaf-agent-push kind private-key app-id "${aid}" installation-id "${iid}" < "${pem}" \
      && echo "stored from ${pem##*/}, app-id ${aid}, installation-id ${iid}" \
      || echo "NOT stored: no key file in ~/Downloads, an ID not found, or secret-tool failed"
    ```

    **Expected:** `stored from russetleaf-agent-push.<date>.private-key.pem, app-id <number>, installation-id <number>`. `NOT stored` means step 2's download is missing or the IDs could not be read: check `ls ~/Downloads/russetleaf-agent-push.*` and `gh auth status`, then run the step again.

4. **Check the item: found,** and that it is the new key; only labels, attributes and the fingerprint are shown, never the key:

    ```bash
    secret-tool search --all service russetleaf-agent-push kind private-key 2>&1 \
      | grep -E '^(label|attribute\.(service|kind|app-id|installation-id)) = '
    pem="$(ls -t ~/Downloads/russetleaf-agent-push.*.private-key.pem 2>/dev/null | head -n 1)"
    cmp -s <(secret-tool lookup service russetleaf-agent-push kind private-key) "${pem}" && echo "keyring item: match" || echo "keyring item: DIFFER"
    printf 'fingerprint: SHA256:'; secret-tool lookup service russetleaf-agent-push kind private-key \
      | openssl rsa -pubout -outform DER 2>/dev/null | openssl sha256 -binary | openssl base64
    ```

    **Expected:** exactly five lines from the search: `label = GitHub russetleaf-agent-push - app private key`, `attribute.service = russetleaf-agent-push`, `attribute.kind = private-key`, `attribute.app-id = <the App ID>` and `attribute.installation-id = <the installation ID>`; then `keyring item: match`; then a `fingerprint: SHA256:` line equal to the new key's fingerprint on the **Key pairs** page. Two lines of any kind from the search mean an old item is left: run step 3 again, which clears both first. That the key **works** (it mints a token) is checked in Part 4, once the installation is reinstated, since a suspended installation refuses every token.

5. **Delete the download:**

    ```bash
    shred -u ~/Downloads/russetleaf-agent-push.*.private-key.pem
    ls ~/Downloads/russetleaf-agent-push.*.private-key.pem 2>/dev/null || echo "no key file left in ~/Downloads"
    ```

    **Expected:** `no key file left in ~/Downloads`.

6. **Delete the old keys:** on the **Key pairs** page (step 1), next to each key whose fingerprint was noted in step 1, click **Delete**, and confirm with **Delete**. **Expected:** the page lists one key, the new one, with the fingerprint step 4 printed. Every token the old keys could mint is now refused at its source, and the yearly renewal's date restarts from today ([ADR 1061](../phase-1-russetleaf-dev/adr/1061-credential-rotation.md)).

### Part 3: Remove what the app should not have pushed

From the entries of the checks' step 2 that did not match, for each repository, from the time the key may have been exposed. Pushes to `agent/` branches are removed by the operator over SSH, since the operator is the rulesets' bypass actor and the App is suspended.

1. **List the open pull requests from `agent/` branches,** to find any opened from an unexpected branch:

    ```bash
    for repo in russetleaf-agent-state russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      gh pr list -R "russetleaf/${repo}" --state open --json number,headRefName,title \
        --jq ".[] | select(.headRefName | startswith(\"agent/\")) | \"${repo} #\(.number) \(.headRefName): \(.title)\""
    done
    ```

    **Expected:** one line per open pull request from an `agent/` branch. Close each one from a branch that did not match, with `gh pr close <number> -R russetleaf/<repository> --comment "Closed: pushed by the agent push credential outside the agents' work (runbook revoke-agent-push-credential)"`. **Expected:** `✓ Closed pull request` and its number.

2. **Delete each unexpected `agent/` branch,** from the repository's shared clone, over SSH. `<repository>` and `<branch>` are those of the entry; the push asks for a touch of a YubiKey (no PIN):

    ```bash
    git -C ~/GitHub/<repository> push origin --delete <branch>
    ```

    **Expected:** `- [deleted]` and the branch's name. A branch that holds an agent's real work as well is not deleted: the agent's next run rebuilds it from its own worktree, and the unexpected commits are dropped with the branch.

3. **Check `main` in `russetleaf-agent-state`,** where the App may push directly: each of the App's pushes to `main` since the exposure has its line in the push log (the checks' step 2). A push to `main` that did not match is reverted with a signed commit of the operator's, pushed over SSH; the rulesets keep any commit from being removed from `main`'s history.

### Part 4: Reinstate the installation

Only once Part 2 is done, so the old keys can no longer mint a token, and Part 3 has removed what should not be there.

1. **Unsuspend it:** open the installation's settings as in Part 1, step 2, and click **Unsuspend**. **Expected:** the page shows **Suspend** again.
2. **Check the new key works,** minting a read-only check token for each repository with the installed token module, which revokes each at once and prints no secret:

    ```bash
    for repo in russetleaf-agent-state russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      python3 -I ~/.local/bin/agent_push_token.py check --repository "${repo}"
    done
    (cd ~/GitHub/russetleaf-docs && rl-agent-push --check); echo "exit $?"
    ```

    **Expected:** for each repository, `Minted a token for <repository>, expiring <time>` followed by `Revoked it`; then `rl-agent-push: minted a token for russetleaf-docs, expiring <time>`, `rl-agent-push: revoked it` and `exit 0`.

3. **Run the audit once, as a dry run,** which prints its findings without posting, pinging or moving its window:

    ```bash
    rl-agent-push-audit --dry-run; echo "exit $?"
    ```

    **Expected:** a line for each entry still unexplained since the audit's last successful run (the entries Part 3 dealt with appear here, since the activity stays in GitHub's history), then `rl-agent-push-audit: <n> finding(s), 0 error(s) since <time>`, and `exit 2` with findings or `exit 0` without. `0 error(s)` shows the audit can mint its tokens again; its next run at 06:00 New York time pings its healthchecks.io check, which then shows up.

4. **Start the agents again:** in the coding agent's session, send `start agents`.

### Part 5: Record

1. Add to the record the end time, the cause, the entries found and what was done with each.
2. Review [risk R37](../security/risk-register.md) with what the incident showed, and the threat model's row for the agents' push credential ([threat model](../security/threat-model.md)).
3. In the [runbook index](../runbooks.md), set this runbook's **Rehearsed** column to the date, for a rehearsal or a real use alike.

## Rehearsal

The spec's acceptance criterion: "The revocation runbook, rehearsed once: after **Suspend**, `rl-agent-push --check` fails; after reinstatement, it succeeds." A rehearsal runs the checks, Part 1 and Part 4 without a real symptom, and records in Part 1 the label of the button in the confirmation dialog and the refused check's status and message. Part 2 is rehearsed with the key's yearly renewal ([ADR 1061](../phase-1-russetleaf-dev/adr/1061-credential-rotation.md)), which it carries out: the spec's "a rehearsal at each yearly key renewal".

## Escalation

- **The workstation may be compromised:** SEV1 for the cluster's credentials on it, handled through the [credential leak runbook](credential-leak.md), with the incident thread in `#rl-critical`; this credential stays suspended until the workstation is rebuilt.
- **GitHub's pages or the installation's settings are unreachable:** uninstalling is not needed while the pages are down; the rulesets still hold the App to `agent/` branches, and the key's tokens last at most an hour each. Contact GitHub Support from `https://support.github.com` once the incident allows.

## Related

- [Agent push credential spec](../specs/phase-1/agent-push-credential.md): the design, and decision 6 (this runbook and the daily audit).
- [Agent push app setup guide](../phase-1-russetleaf-dev/setup/agent-push-app.md): creating the App, its key and the keyring item.
- [Credential leak runbook](credential-leak.md): every other credential, and the order of a leak's response.
- [ADR 1061](../phase-1-russetleaf-dev/adr/1061-credential-rotation.md): the key's yearly renewal.
- [ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md): incident response and the runbook index.

## References

- GitHub: ["Reviewing and modifying installed GitHub Apps"](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps) (**Your organizations**, **Settings**, **Third-party Access**, **GitHub Apps**, **Configure**, **Suspend** and **Unsuspend**), checked 2026-12-29 <!-- style: allow -->
- GitHub: ["Suspending a GitHub App installation"](https://docs.github.com/en/apps/maintaining-github-apps/suspending-a-github-app-installation), checked 2026-12-29
- GitHub: ["Managing private keys for GitHub Apps"](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps), checked 2026-12-29
- GitHub: ["Using the activity view to see changes to a repository"](https://docs.github.com/en/repositories/viewing-activity-and-data-for-your-repository/using-the-activity-view-to-see-changes-to-a-repository) and ["List repository activities"](https://docs.github.com/en/rest/repos/repos#list-repository-activities), checked 2026-12-29
- NIST: [SP 800-53 Rev. 5](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf), IA-5 d. (page 70), as quoted in the spec's decision 6, checked 2026-12-29
