#!/usr/bin/env bash
# İnce sarmalayıcı: asıl işi platformdan bağımsız refresh_docs.py yapar.
# Windows'ta doğrudan: python scripts/refresh_docs.py
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$here/refresh_docs.py" "$@"
