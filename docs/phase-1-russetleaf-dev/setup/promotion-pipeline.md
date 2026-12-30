# Promotion pipeline setup guide

The step-by-step procedure for the parts of the promotion pipeline (Phase 1 [step 5.7](../plan.md#step-57-promotion-pipeline-staging--prod), [spec](../../specs/phase-1/5.7-promotion-pipeline.md)) that are done by hand: the second private key of the App `russetleaf-promotion`, held by `russetleaf-gitops`'s `promotion` environment for the job `promote-to-prod` (decision 3A), the label `schema-change`, and the order in which the pipeline's changes are merged and applied. The pipeline itself is code: the workflows `staging-promotion` and `verify-references` and the PreSync backup in `russetleaf-gitops`, the PostSync Job `wordpress-update-db` in `russetleaf-wordpress`'s chart, and the environment and required check in `russetleaf-infra/envs/github`.

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

## What to have ready

- The App `russetleaf-promotion`, created and installed on `russetleaf-gitops` with its first key in Bitwarden, by the [step 5.3](../plan.md#step-53-image-promotion) setup guide: the item `GitHub russetleaf-promotion - release environment private key` with its field `Key fingerprint`, which Part 1 checks before any key is made and Part 2 step 2 reads to refuse the first key's file (it stops if the field is missing).
- The workstation's `gh` signed in as the operator with the `admin:org` scope, and the Bitwarden CLI signed in to the project's account in its own data folder (Part 1 checks both: the sign-in and its scopes on the first block's first line, the vault in the second block).
- `russetleaf-infra`'s change that adds the `promotion` environment applied (`github_repository_environment.new["russetleaf-gitops/promotion"]`), for Part 3.

## Part 1: Read-only checks

Nothing here changes anything (the unlock at the end only opens the vault in this terminal). First the GitHub side:

```bash
gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
gh api repos/russetleaf/russetleaf-gitops --jq '"allow_auto_merge: \(.allow_auto_merge)"'
gh api orgs/russetleaf/installations --jq '.installations[] | select(.app_slug == "russetleaf-promotion") | "\(.app_slug) \(.repository_selection)"'
gh api repos/russetleaf/russetleaf-gitops/environments --jq '.environments[].name'
gh label list --repo russetleaf/russetleaf-gitops --search schema-change --json name --jq '.[].name'
```

Expected: signed in as the operator with `admin:org` among the scopes (the `Token scopes` line appears only for a classic or OAuth token); `allow_auto_merge: true` (the Renovate guide's Part 6 turned it on; staging's bump pull requests merge by it); `russetleaf-promotion selected`; the environments listed include `promotion`; no `schema-change` line when the label does not exist yet. If `allow_auto_merge` is `false`, Part 4 step 1 turns it on. If `promotion` is missing, apply `russetleaf-infra`'s change first.

GitHub's page for the installations list says that classic tokens "need the admin:read scope to use this endpoint" and that "The authenticated user must be an organization owner" ([list app installations for an organization](https://docs.github.com/en/rest/orgs/orgs#list-app-installations-for-an-organization)); `admin:read` is not one of the classic scopes GitHub lists, so the guide relies on `admin:org`, and the screen decides. If `admin:org` is missing from the scopes, or the installations line is empty or refused while the App is installed, refresh the token's scopes with this block, on its own and not logged, since it prompts ([`gh auth refresh`](https://cli.github.com/manual/gh_auth_refresh): `-s, --scopes` "Additional authentication scopes for gh to have"): it prints a one-time code and asks for Enter to open GitHub's device page in the browser, where the code is entered; GitHub then asks for the sign-in, the username and password from the Bitwarden item `GitHub personal - operator login`, then a YubiKey touch. Then run the block above again:

```bash
gh auth refresh -h github.com -s admin:org
```

Expected: `✓ Authentication complete.`, and the block above then shows `admin:org` among the scopes.

Then the Bitwarden CLI and the first key's item, before any key is made in Part 2: the data folder is set, the block checks that it is signed in to the project's account and whether it is unlocked, and, when it is unlocked, whether the first key's item `GitHub russetleaf-promotion - release environment private key` has its field `Key fingerprint`, which Part 2 step 2 reads to refuse the first key's file. Only `set` or `empty` is printed, never the value. A hand-off logs each block in a child shell, so an `export` there does not last: every later block that runs `bw` sets the data folder itself and stops unless the project's vault is unlocked.

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
if [ "$(bw status | jq -r .status)" = unlocked ]; then
  bw sync
  f1="GitHub russetleaf-promotion - release environment private key"
  bw list items --search "${f1}" | jq -r --arg n "${f1}" '"first key Key fingerprint: \(if ([.[] | select(.name == $n) | .fields[]? | select(.name == "Key fingerprint") | .value | select((. // "") != "")] | length) > 0 then "set" else "empty" end)"'
  unset f1
else
  echo "first key Key fingerprint: not checked (vault locked)"
fi
```

Expected: `project vault: yes` (the data folder is signed in to the project's account, whose address is at `russetleaf.dev`; only yes or no is printed, never the address), `Bitwarden unlocked`, `Syncing complete.` (the sync brings in items saved on another device, so the check sees the current vault), and `first key Key fingerprint: set`. If it prints `project vault: NO`, the data folder is not signed in to the project's account: stop, and go no further until the Bitwarden CLI sign-in of the [account sign-in guide](account-sign-in.md) has been done in this data folder and this check prints `project vault: yes`. If it prints `first key Key fingerprint: empty`, the first key's item is missing or has no `Key fingerprint` field: stop, and add the field by step 5.3's guide first, so Part 2 never makes a key it cannot save. If it prints `Bitwarden LOCKED`, unlock it with this block, on its own and not logged, since `bw unlock` asks `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. It sets the data folder too, so both variables last in the terminal; then run the check block above again:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
export BW_SESSION="$(bw unlock --raw)"
```

## Part 2: The second key

GitHub: "Click **New key**", and an App can have "up to 25 private keys" ([managing private keys for GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps)). A second key, rather than a copy of the first, lets either be revoked without the other.

1. **Make the key:** go to `https://github.com`, click the profile picture → **Your organizations** → **Settings** next to `russetleaf` → **Developer settings** → **GitHub Apps** → **Edit** next to `russetleaf-promotion`; in the left sidebar, select **Credentials**, then **Key pairs**, then **New key** (the path step 5.3's guide gives from GitHub's documentation; the screen may label the menu item **Organizations** and the list **Registered GitHub Apps**: follow the screen). GitHub may ask to confirm access with a security key first: touch a YubiKey. Expected: the browser downloads `russetleaf-promotion.<date>.private-key.pem`, and the **Key pairs** list shows two keys, each with its SHA-256 fingerprint. <!-- style: allow -->
2. **Save the key in Bitwarden,** as a **Note** item named `GitHub russetleaf-promotion - promotion environment private key`, the key in the note, and the custom fields `App ID`, `Client ID` and `Installation ID`, read from GitHub's API, and `Key fingerprint`, the key's SHA-256 fingerprint as `SHA256:<base64>`, computed as GitHub's documentation gives it, to match the **Key pairs** list when revoking (the same fields, in the same order, as the first key's item from step 5.3); the command stops when the file or an ID is missing. jq reads the key from the file with `--rawfile` ("This option reads in the named file and binds its content to the given global variable", from the manual of `jq`), so the key never appears on a command line, where other processes of the same user could read it:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
    if [ "${st}" != unlocked ]; then
      echo "Bitwarden ${st}: unlock the project's vault as in Part 1, then run this block again"
    else
      pem="$(ls -t ~/Downloads/russetleaf-promotion.*.private-key.pem 2>/dev/null | head -n 1)"
      ids="$(gh api apps/russetleaf-promotion --jq '[.id, .client_id] | @tsv' 2>/dev/null | grep -E '^[0-9]+[[:space:]][^[:space:]]+$')"
      inst="$(gh api orgs/russetleaf/installations --jq '.installations[] | select(.app_slug == "russetleaf-promotion") | .id')"
      fp=""
      if [ -n "${pem}" ] && openssl rsa -in "${pem}" -check -noout 2>/dev/null | grep -qx 'RSA key ok'; then
        fp="SHA256:$(openssl rsa -in "${pem}" -pubout -outform DER 2>/dev/null | openssl sha256 -binary | openssl base64)"
      fi
      bw sync
      f1="GitHub russetleaf-promotion - release environment private key"
      firstfp="$(bw list items --search "${f1}" | jq -r --arg n "${f1}" '[.[] | select(.name == $n) | .fields[]? | select(.name == "Key fingerprint") | .value | select((. // "") != "")] | join(" ")')"
      have="$(bw list items --search "GitHub russetleaf-promotion - promotion environment private key" \
        | jq '[.[] | select(.name == "GitHub russetleaf-promotion - promotion environment private key")] | length')"
      if [ -z "${firstfp}" ]; then
        echo "the first key's item has no Key fingerprint (or is missing), so its file cannot be told apart: not saved"; fp=""
      elif [ -n "${fp}" ] && [[ " ${firstfp} " == *" ${fp} "* ]]; then
        echo "the newest key file is the first key's (release environment): not saved"; fp=""
      fi
      [ "${have}" = 0 ] || { echo "an item with this name already exists: not saved, run step 3"; fp=""; }
      [ -n "${pem}" ] && [ -n "${ids}" ] && [ -n "${inst}" ] && [ -n "${fp}" ] && bw get template item \
        | jq --arg n "GitHub russetleaf-promotion - promotion environment private key" --rawfile notes "${pem}" \
             --arg fp "${fp}" --arg aid "$(cut -f1 <<<"${ids}")" --arg cid "$(cut -f2 <<<"${ids}")" --arg iid "${inst}" \
          '.type = 2 | .secureNote = {type: 0} | .name = $n | .notes = $notes | .login = null
           | .fields = [{name: "App ID", value: $aid, type: 0}, {name: "Client ID", value: $cid, type: 0},
                        {name: "Installation ID", value: $iid, type: 0}, {name: "Key fingerprint", value: $fp, type: 0}]' \
        | bw encode | bw create item >/dev/null && echo "item created" || echo "item NOT created"
      bw sync
      echo "file: $(basename "${pem:-MISSING}")"; echo "fingerprint: ${fp}"
      unset pem ids inst fp f1 firstfp have
    fi
    unset st
    ```

    Expected: `item created`, `Syncing complete.`, the file's name, and a fingerprint, `SHA256:` then base64, that matches the newer of the two keys in the **Key pairs** list. `item NOT created` means one of: the key file is missing or is not a readable RSA private key (tested with `openssl rsa -check`, "This option checks the consistency of an RSA private key", [openssl-rsa](https://docs.openssl.org/3.0/man1/openssl-rsa/), and the test reads its output line `RSA key ok`, since the command exits 0 on a failed check when `-noout` is given ([apps/rsa.c](https://raw.githubusercontent.com/openssl/openssl/openssl-3.0/apps/rsa.c)); a fingerprint alone proves nothing, since `openssl sha256` of an empty input still prints a hash), an ID is empty (on a missing App, `gh api` prints GitHub's error body instead of applying `--jq`; the `grep` keeps only an ID pair), the newest file is the first key's from step 5.3 (printed as such; download this key again in step 1), the first key's item `GitHub russetleaf-promotion - release environment private key` is missing or has no `Key fingerprint` field (printed as such; step 5.3's guide gives the field, and it is added there first), or an item with this name already exists (printed as such; step 3 checks it, so a rerun never makes a second item).

3. **Check the item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)): it is **found** by its exact name, with its note and each field filled, and it **works**: an installation token minted with the key from the item (signed in memory, never written to disk) has the App's permissions. Only the permissions are printed, never the token, which is revoked in the same block:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
    if [ "${st}" != unlocked ]; then
      echo "Bitwarden ${st}: unlock the project's vault as in Part 1, then run this block again"
    else
      b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
      n="GitHub russetleaf-promotion - promotion environment private key"
      item="$(bw list items --search "${n}" | jq --arg n "${n}" '[.[] | select(.name == $n)]')"
      jq -r --arg n "${n}" '"\(length) item(s) named \($n)", (.[] | "notes: \(if (.notes // "") == "" then "empty" else "set" end)", (.fields[]? | "\(.name): \(if (.value // "") == "" then "empty" else "set" end)"))' <<<"${item}"
      cid="$(jq -r '.[0].fields[]? | select(.name == "Client ID") | .value' <<<"${item}")"
      iid="$(jq -r '.[0].fields[]? | select(.name == "Installation ID") | .value' <<<"${item}")"
      now="$(date +%s)"
      hp="$(printf '{"alg":"RS256","typ":"JWT"}' | b64url).$(printf '{"iat":%d,"exp":%d,"iss":"%s"}' "$((now - 60))" "$((now + 540))" "${cid}" | b64url)"
      sig="$(printf '%s' "${hp}" | openssl dgst -sha256 -sign <(jq -r '.[0].notes' <<<"${item}") | b64url)"
      resp="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
        | curl -s -X POST -H 'Accept: application/vnd.github+json' --header @- \
          "https://api.github.com/app/installations/${iid}/access_tokens")"
      jq -S -c '{token: (if (.token // "") == "" then "NONE" else "minted" end), permissions}' <<<"${resp}"
      tok="$(jq -r '.token // empty' <<<"${resp}")"
      [ -n "${tok}" ] && printf 'Authorization: Bearer %s\n' "${tok}" \
        | curl -s -o /dev/null -w 'revoked: %{http_code}\n' -X DELETE --header @- https://api.github.com/installation/token
      unset -f b64url; unset n item cid iid now hp sig resp tok
    fi
    unset st
    ```

    Expected: `1 item(s) named GitHub russetleaf-promotion - promotion environment private key`, `notes: set`, `App ID: set`, `Client ID: set`, `Installation ID: set`, `Key fingerprint: set`; a line with `"token":"minted"` and the permissions `"contents":"write"`, `"metadata":"read"` and `"pull_requests":"write"`; then `revoked: 204`. Anything else: keep the `.pem` file and fix the item. If the count is more than 1 (items made before step 2 refused a second one, or by hand), run this block, which keeps the item whose `Key fingerprint` matches a key file in `~/Downloads` and deletes every other item of this name permanently, then run this step's block again:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
    if [ "${st}" != unlocked ]; then
      echo "Bitwarden ${st}: unlock the project's vault as in Part 1, then run this block again"
    else
      n="GitHub russetleaf-promotion - promotion environment private key"
      fps=""
      for f in ~/Downloads/russetleaf-promotion.*.private-key.pem; do
        [ -e "${f}" ] && openssl rsa -in "${f}" -check -noout 2>/dev/null | grep -qx 'RSA key ok' \
          && fps="${fps} SHA256:$(openssl rsa -in "${f}" -pubout -outform DER 2>/dev/null | openssl sha256 -binary | openssl base64)"
      done
      items="$(bw list items --search "${n}" | jq -c --arg n "${n}" '[.[] | select(.name == $n) | {id, fp: ([.fields[]? | select(.name == "Key fingerprint") | .value][0] // "")}]')"
      keep="$(jq -r --arg fps "${fps} " '[.[] | select(.fp as $f | $f != "" and ($fps | contains(" " + $f + " ")))][0].id // empty' <<<"${items}")"
      if [ -z "${keep}" ]; then
        echo "no item matches a key file in ~/Downloads: nothing deleted"
      else
        for id in $(jq -r --arg k "${keep}" '.[] | select(.id != $k) | .id' <<<"${items}"); do
          bw delete item "${id}" --permanent >/dev/null && echo "extra item deleted"
        done
      fi
      bw sync
      unset n fps f items keep id
    fi
    unset st
    ```

    Expected: one `extra item deleted` line for each extra item, then `Syncing complete.`; `no item matches a key file in ~/Downloads: nothing deleted` means the downloaded file is gone: delete the App's newest key under **Key pairs** and start again from step 1.

4. **Delete the downloaded file** once the item checks out. `~/Downloads` may also hold the first key's file from step 5.3, whose name has the same pattern, so the block shreds only the file whose fingerprint equals the item's `Key fingerprint`:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
    if [ "${st}" != unlocked ]; then
      echo "Bitwarden ${st}: unlock the project's vault as in Part 1, then run this block again"
    else
      n="GitHub russetleaf-promotion - promotion environment private key"
      want="$(bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)][0].fields[]? | select(.name == "Key fingerprint") | .value')"
      for f in ~/Downloads/russetleaf-promotion.*.private-key.pem; do
        [ -e "${f}" ] || continue
        got="SHA256:$(openssl rsa -in "${f}" -pubout -outform DER 2>/dev/null | openssl sha256 -binary | openssl base64)"
        if [ -n "${want}" ] && [ "${got}" = "${want}" ]; then
          shred -u "${f}" && echo "shredded: $(basename "${f}")"
        else
          echo "kept: $(basename "${f}") (another key)"
        fi
      done
      unset n want f got
    fi
    unset st
    ```

    Expected: `shredded: russetleaf-promotion.<date>.private-key.pem`, the file step 2 saved, and a `kept:` line only for another key's file. No `shredded:` line means the item's fingerprint is missing or matches no file: run step 3 again before going on.

## Part 3: The promotion environment's values

Put the key and the Client ID in the `promotion` environment of `russetleaf-gitops`, which deploys only from `main`. The block sets the Bitwarden data folder itself and stops unless the project's vault is unlocked (Part 1 has the check and the unlock). The key goes to `gh secret set` on standard input, never on a command line; the Client ID, which is not secret, is a variable. The block first checks that the environment exists, and sets nothing if it does not, or if the item's key or Client ID is missing:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
if [ "${st}" != unlocked ]; then
  echo "Bitwarden ${st}: unlock the project's vault (Part 1), then run this block again"
elif ! gh api repos/russetleaf/russetleaf-gitops/environments/promotion --jq '.name, .deployment_branch_policy'; then
  echo "environment promotion missing: apply russetleaf-infra's change first, stop"
else
  n="GitHub russetleaf-promotion - promotion environment private key"
  item="$(bw list items --search "${n}" | jq -c --arg n "${n}" '[.[] | select(.name == $n)][0] // empty')"
  key="$(jq -r '.notes // empty' <<<"${item}")"
  cid="$(jq -r '.fields[]? | select(.name == "Client ID") | .value' <<<"${item}")"
  if [ -n "${key}" ] && [ -n "${cid}" ]; then
    printf '%s' "${key}" | gh secret set PROMOTION_APP_PRIVATE_KEY --env promotion --repo russetleaf/russetleaf-gitops
    gh variable set PROMOTION_APP_CLIENT_ID --env promotion --repo russetleaf/russetleaf-gitops --body "${cid}"
    gh secret list --env promotion --repo russetleaf/russetleaf-gitops
    gh variable list --env promotion --repo russetleaf/russetleaf-gitops | cut -f1
    gh api repos/russetleaf/russetleaf-gitops/environments/promotion/deployment-branch-policies --jq '.branch_policies[].name'
  else
    echo "promotion key or Client ID not set: item missing or incomplete, stop"
  fi
  unset n item key cid
fi
unset st
```

Expected: `promotion` and `{"custom_branch_policies":true,"protected_branches":false}`; the secret `PROMOTION_APP_PRIVATE_KEY` and the variable `PROMOTION_APP_CLIENT_ID` listed; and `main` as the only branch policy. In a logged block `gh` prints no `✓` lines, since it prints them only to a terminal; on a 404, `gh api` prints GitHub's error body and `gh: Not Found (HTTP 404)`, then the block's `environment promotion missing` line. The listing shows the values are stored, not that they are right: the first run of `promote-to-prod` (the acceptance tests) shows they work.

## Part 4: Auto-merge and the label `schema-change`

1. **Auto-merge, only if Part 1 printed `allow_auto_merge: false`:** staging's bump pull requests merge by it. `gh repo edit`'s `--enable-auto-merge` is "Enable auto-merge functionality" ([`gh repo edit`](https://cli.github.com/manual/gh_repo_edit)):

    ```bash
    gh repo edit russetleaf/russetleaf-gitops --enable-auto-merge
    gh api repos/russetleaf/russetleaf-gitops --jq '"allow_auto_merge: \(.allow_auto_merge)"'
    ```

    Expected: `allow_auto_merge: true` (and `✓ Edited repository russetleaf/russetleaf-gitops` before it, only on a terminal). Skip this step when Part 1 already printed `true`.

2. **The label:** `promote-to-prod` labels a production pull request `schema-change` when the release changes `$wp_db_version`; the label is created once, here, so the job adds an existing label:

    ```bash
    gh label create schema-change --repo russetleaf/russetleaf-gitops --color B60205 \
      --description "The release changes WordPress's database schema: high risk, merged by the operator in a window"
    gh label list --repo russetleaf/russetleaf-gitops --search schema-change --json name,description --jq '.[] | "\(.name): \(.description)"'
    ```

    Expected: `✓ Label "schema-change" created in russetleaf/russetleaf-gitops` (only on a terminal), then the label with its description. `gh label list --search` also searches descriptions, so a line for another label whose description names `schema-change` is not this one.

## Part 5: The order of the changes

The promotion pipeline rests on four other steps' changes, built in parallel: step 5.3 (the App `russetleaf-promotion`, its `release` environment, the bump job and the check `promotion-paths`), step 5.4 (the kind tests `ci-kind` and `kind-platform`), step 5.5 (the runners, the `dispatch` environment and the trigger check `security / workflow-triggers`) and step 5.6 (staging and `staging-test`). Each change is a pull request, merged once its checks pass, and each `russetleaf-infra` change is applied before the next change that needs it, in this order:

1. **Step 5.5:** `russetleaf-infra`'s runner label and `dispatch` environment; then each repo's `ci.yml` calling the shared trigger check; then `russetleaf-infra`'s ruleset change requiring `security / workflow-triggers`.
2. **Step 5.4:** `russetleaf-infra`'s Actions allow-list (`helm/kind-action`); then the `russetleaf-wordpress` and `russetleaf-gitops` builds that add `ci-kind` and `kind-platform`. Step 5.4's own ruleset change is not applied on its own: its checks are in step 5.7's final list (item 6).
3. **Step 5.3:** `russetleaf-infra`'s `release` environment in `russetleaf-wordpress`; then `russetleaf-gitops`' `promotion-paths` workflow and tool; then `russetleaf-wordpress`' bump job. Step 5.3's ruleset change, requiring `promotion-paths`, is folded into item 6 the same way. Its environment is written another way from steps 5.5 and 5.7: an entry in `local.environments` with `policy_id = null`, with the import blocks filtered through `local.environments_imported`, while steps 5.5 and 5.7 add created environments to the map `new_environments`. Whichever of the step 5.3 and step 5.7 branches merges second moves `release` into `new_environments` and drops `environments_imported`, so `envs/github` has one place for every environment it creates; the plan must then show only the creation of the new environments and no change to the imported ones.
4. **Step 5.6:** staging's overlay `apps/wordpress/overlays/onprem-staging`, the Application `wordpress-staging` in `bootstrap/onprem/wordpress-staging.yaml`, and `staging-test` in `russetleaf-onprem-jobs`.
5. **Step 5.7:**
    1. `russetleaf-wordpress`: the chart's PostSync Job `wordpress-update-db`, released by the release workflow.
    2. `russetleaf-infra`: the `promotion` environment (`envs/github`), then Parts 3 and 4 of this guide.
    3. `russetleaf-gitops`: the PreSync backup and Argo CD's health check for `Backup`, then `verify-references`, then `staging-promotion`; Argo CD applies its own new health check before the next sync of `wordpress` relies on it.
6. **Last, `russetleaf-infra`'s required checks:** the change on the branch `prep-5.7-required-check`, whose lists are the state after all of the above: `russetleaf-gitops` requires `kind-platform`, `promotion-paths`, `security / workflow-triggers` and `verify-references` beside its earlier checks, and `russetleaf-wordpress` requires `ci-kind`. It is applied only once every workflow it names has reported on a pull request on its repo's `main`, since a required check that never reports blocks every pull request; a high-risk change to a security control, with its **Change** section. A branch that changes `ruleset_checks` before it is rebased on the newest `main` and keeps every check already there, so no apply removes a check.

> [!IMPORTANT]
> Pending the operator (the [step 5.7 spec](../../specs/phase-1/5.7-promotion-pipeline.md)): step 5.3's `promotion-paths` lets the App change only production's two files, so it would fail this step's staging bump, which the same App makes and which merges automatically. Until that decision is answered, item 3's ruleset part (requiring `promotion-paths`) and item 6 are not applied.

## Checks

- [ ] The App `russetleaf-promotion` has two keys, the newer one's fingerprint in the Bitwarden item `GitHub russetleaf-promotion - promotion environment private key`, which is found and mints a token with `contents: write`, `pull_requests: write` and `metadata: read` (Part 2).
- [ ] The `promotion` environment deploys only from `main`, with `PROMOTION_APP_PRIVATE_KEY` and `PROMOTION_APP_CLIENT_ID` (Part 3).
- [ ] `russetleaf-gitops` allows auto-merge, and the label `schema-change` exists on it (Part 4).
- [ ] The plan step's acceptance tests, in the [spec](../../specs/phase-1/5.7-promotion-pipeline.md#acceptance-criteria).

## If something goes wrong

- **The token is not minted:** the item's Client ID or Installation ID is wrong, or the key in the note is not the one GitHub holds; compare the item's `Key fingerprint` with the **Key pairs** list, and make a new key if they differ, deleting the one with no item.
- **A key may have leaked:** revoke it in the **Key pairs** list (the fingerprint in its Bitwarden item tells which), then follow the credential leak runbook.

## References

- GitHub: [managing private keys for GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps) ("Click **New key**", the fingerprint command, "up to 25 private keys"), checked 2026-12-28
- jq: [manual](https://jqlang.org/manual/) (`--rawfile`), checked 2026-12-28
- GitHub CLI: [`gh secret set`](https://cli.github.com/manual/gh_secret_set), [`gh variable set`](https://cli.github.com/manual/gh_variable_set), [`gh label create`](https://cli.github.com/manual/gh_label_create), [`gh repo edit`](https://cli.github.com/manual/gh_repo_edit) (`--enable-auto-merge`), checked 2026-12-28
- GitHub: [list app installations for an organization](https://docs.github.com/en/rest/orgs/orgs#list-app-installations-for-an-organization) (the scope and owner requirements), checked 2026-12-28
- [Step 5.7 spec](../../specs/phase-1/5.7-promotion-pipeline.md), checked 2026-12-28
