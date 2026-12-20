#!/usr/bin/env bash
# Uso: ./release.sh 1.3.0
# Roda os testes, regenera vocab_miner.zip, commita e cria a tag v<versão>.
# Não faz push: ao final, rode o comando impresso. O push da tag dispara
# .github/workflows/release.yml, que publica o GitHub Release com o zip.
set -euo pipefail

VERSION="${1:-}"
if [[ ! "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "Uso: $0 X.Y.Z (ex: 1.3.0)" >&2; exit 1
fi
TAG="v$VERSION"

if [[ "$(git branch --show-current)" != "main" ]]; then
  echo "Rode a partir da branch main (faça merge do PR antes)." >&2; exit 1
fi
if [[ -n "$(git status --porcelain)" ]]; then
  echo "Working tree sujo: commite ou descarte as mudanças antes." >&2; exit 1
fi
if git rev-parse "$TAG" >/dev/null 2>&1; then
  echo "A tag $TAG já existe." >&2; exit 1
fi

python3 -m pytest tests/ -q
./build.sh
git add vocab_miner.zip
if git diff --cached --quiet; then
  echo "vocab_miner.zip não mudou; nada para commitar."
else
  git commit -m "chore: regenerate vocab_miner.zip for $TAG"
fi
git tag -a "$TAG" -m "$TAG"

echo
echo "Pronto. Para publicar: git push origin main $TAG"
