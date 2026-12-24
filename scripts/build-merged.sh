#!/usr/bin/env bash
# 把主 skill 和全部 references 合并成单文件，供网页版 AI 上传知识库。
# 用法：bash scripts/build-merged.sh [输出路径]，默认写到仓库根目录。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILL_DIR="$ROOT/skills/euro-grad-apply"
OUT="${1:-$ROOT/euro-grad-apply-full.md}"

SNAPSHOT_LINE="$(grep -m1 '^> .*内容快照.*下次复审' "$ROOT/README.md")" ||
  { echo "错误：README.md 缺少内容快照/下次复审行" >&2; exit 1; }

{
  cat <<EOF
# Euro Grad Apply · 全部内容合并版（单文件）

$SNAPSHOT_LINE
> 本文件是给网页版 AI 知识库 / Projects 上传的单文件版本。它包含主 skill 与 references，不提供 slash command，也不具备文件读写能力。
> 需要生成可编辑 \`/euro-cv\` HTML 成品或使用场景命令时，请安装完整插件；本文件由源文件自动合并生成，**请勿手动编辑**。

> 源仓库：https://github.com/Harry-Sun0529/euro-grad-apply

---

EOF
  cat "$SKILL_DIR/SKILL.md"
  echo
  for f in "$SKILL_DIR"/references/*.md; do
    printf '\n---\n\n<!-- ===== 来源文件: references/%s ===== -->\n\n' "$(basename "$f")"
    cat "$f"
    echo
  done
} > "$OUT"

echo "已生成 $OUT"
