#!/bin/sh
# One-time setup of the tracking backend on the free "Token Commons"
# Cloudflare account (docs/history/design-notes.md §17). Safe to run again.
set -e
cd "$(dirname "$0")/.."
if grep -q SET_BY_SETUP_SCRIPT wrangler.jsonc; then
  out=$(npx wrangler d1 create token-commons 2>&1) || {
    echo "$out" | grep -qi "already exists" || { echo "$out"; exit 1; }
    out=$(npx wrangler d1 info token-commons --json)
  }
  id=$(printf '%s\n' "$out" | grep -Eo '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}' | head -1)
  [ -n "$id" ] || { echo "Could not find the database id in:"; echo "$out"; exit 1; }
  sed -i.bak "s/SET_BY_SETUP_SCRIPT/$id/" wrangler.jsonc && rm wrangler.jsonc.bak
  echo "Database id $id written to wrangler.jsonc. Commit that change."
fi
npx wrangler d1 execute token-commons --remote --file backend/schema.sql
npx wrangler deploy
