#!/bin/bash
# one isolated Codex request; prompt from a file, last message to a file
codex exec --sandbox read-only --ignore-user-config --ignore-rules --ephemeral --skip-git-repo-check \
  -c project_doc_max_bytes=0 -m "$1" -c model_reasoning_effort="\"$2\"" -o "$3" "$(cat prompt.txt)" < /dev/null > "$3.log" 2>&1
echo "exit=$?"
