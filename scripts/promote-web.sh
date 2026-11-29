#!/bin/sh
set -eu
set +x
umask 077
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
export REGCTL_CONFIG="$temp/registry.json"
source_ref=$(cat web.promotion-source)
target_repo=$(cat web.repository)
source_host=${source_ref%%/*}
target_host=${target_repo%%/*}
digest=${source_ref##*@}
if [ -n "${VVUE_HARBOR_CA:-}" ]; then
  regctl registry set "$source_host" --skip-check --cacert "$(cat "$VVUE_HARBOR_CA")"
fi
printf '%s' "$SOURCE_PASSWORD" | regctl registry login "$source_host" --user "$SOURCE_USER" --pass-stdin
if [ -n "${VVUE_STAGING_HARBOR_CA:-}" ]; then
  regctl registry set "$target_host" --skip-check --cacert "$(cat "$VVUE_STAGING_HARBOR_CA")"
fi
printf '%s' "$DEST_PASSWORD" | regctl registry login "$target_host" --user "$DEST_USER" --pass-stdin
target_ref="$target_repo:promote-${digest#sha256:}"
regctl image copy "$source_ref" "$target_ref"
regctl image digest "$target_ref" > web.digest
test "$(cat web.digest)" = "$digest"
