#!/bin/sh
set -eu
export GIT_SSH_COMMAND='ssh -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$VVUE_PIPELINE_DIR/scripts/github_known_hosts" -i "$GITOPS_KEY"'
case "$1" in
  checkout)
    git clone --branch master --single-branch ssh://git@ssh.github.com:443/Eundms/k8s-gitops.git gitops
    git -C gitops config user.name 'VVUE Jenkins'
    git -C gitops config user.email 'jenkins@vvue.local'
    ;;
  push)
    git -C gitops push origin HEAD:refs/heads/master
    ;;
  *) exit 2 ;;
esac
