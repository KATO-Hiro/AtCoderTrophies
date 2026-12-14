# backend の型チェックを mypy から ty へ移行

**最終更新日**: 2026-12-14

backend の型チェックを mypy から [ty](https://docs.astral.sh/ty/) 1.4.0 に移した記録である。コードと git 履歴からは読み取れない「分かった事実」「決めたことと理由」「運用」「残っていること」をまとめる。設定の中身は `backend/pyproject.toml` の `[tool.ty]` と `[tool.ruff.lint]`、手順は各 PR とコミットを参照。

---

## 1. 状態

| PR | 内容 | 状態 |
| --- | --- | --- |
| #2662 | 事前整理（mypy のまま）: 不要な `# type: ignore` の削除、`types-requests` の削除、`Iterator` → `Generator` | マージ済み |
| #2663 | ruff の `ANN` を有効化（`ANN401` は除外） | マージ済み |
| `ty-switch` ブランチの PR | mypy → ty、`[tool.ty]`、Dependabot、VS Code、エージェント向けの文書 | レビュー中 |

### 1.1 未確認の項目

- [ ] VS Code の ty 拡張で、backend の import（`fastapi`、`requests`、`api.*`）が解決できる。`ty.configuration` の `./backend/.venv` がワークスペースのルート基準で解決されるかは、文書に記載がない
- [ ] ty の更新が、Dependabot のまとめ PR ではなく単独の PR で届く（次の ty のリリース後）

---

## 2. 分かった事実（2026-12-14、ty 1.4.0）

### 2.1 ty

- ty は 2026-12 に安定版（1.x）になった。[バージョン方針](https://docs.astral.sh/ty/reference/versioning/)では、patch はバグ修正だけ、minor は新しい型エラーを出すことがある
- mypy の `disallow_untyped_defs` に当たる設定はない。注釈のない関数の中身は、既定で検査する
- mypy の `warn_return_any` に当たるのは `unsound-return`。既定は `ignore`
- warning は既定では終了コード 0。使われていない `# type: ignore` は warning（`unused-type-ignore-comment`）になる
- VS Code の ty 拡張は、既定で Python 拡張の言語サーバーを無効にし、ホバーや補完も担当する（[公式](https://docs.astral.sh/ty/editors/)）

### 2.2 このリポジトリで確かめたこと

- 移行前のコードを ty にかけると、0 errors / 5 warnings だった。内訳は、不要な `# type: ignore` 4 件と、`@contextmanager` の戻り値を `Iterator` と書く非推奨 1 件
  - mypy は非推奨（deprecated）を既定で報告しないので、後者は ty で初めて見つかった
- requests 2.34.2 は型情報（`py.typed`）を同梱している。`types-requests` は mypy でも ty でも不要
- `namespace_packages` と `explicit_package_bases` がなくても、ty は `api.*` の import を解決できる
- mypy の `exclude = ["__pycache__", ".venv"]` は ty では不要。ty は `.venv` を既定で除外し、`src.include` の範囲外でもある。`__pycache__` は既定では除外しないが、中身は `.pyc` だけで、ty は `.py` と `.pyi` しか読まない
- リポジトリのルートから ty を動かすと、次のようになる
  - ルートに `pyproject.toml` がないので、仮のプロジェクトとして扱う。`backend/pyproject.toml` の `[tool.ty]` は読まない
  - `backend/.venv` を見つけられず、`fastapi` などの import が 16 件エラーになる。`environment.python` で venv を指定すると 0 件になる
  - `api.*` は venv に editable install されているので、venv さえ見つかれば解決できる
- `uv add` / `uv remove` は、`pyproject.toml` の dev 依存リストにあるグループ間の空行も消す

---

## 3. 決定事項と理由

| 決定 | 理由 |
| --- | --- |
| 3 つの PR に分け、mypy と ty の並行運用はしない | 移行前の時点で ty の error が 0 件だった。型チェッカーに依存しない修正を先に入れ、切り替えの PR を設定の変更だけにする |
| 型注釈の漏れは ruff の `ANN` で検出し、`ANN401` は除外する | ty に `disallow_untyped_defs` がない。テストで `**kwargs: Any` と `-> Any` を使っている |
| `unsound-return` を `error` にする | mypy の `warn_return_any` と同じ検査を残す |
| `error-on-warning = true` | mypy と同じく、指摘が 1 件でもあれば CI を落とす。不要な `# type: ignore` や非推奨 API の利用もこれで止まる |
| Python の版は `[tool.ty]` に書かない | ty は `requires-python` から 3.12 を読む |
| 検査対象は `src.include = ["api", "tests"]` で設定に書く | `make check` と VS Code で範囲をそろえる |
| ty は dev 依存として `uv.lock` で版を固定し、`uvx` では動かさない | ローカルと CI で同じ版を使い、Dependabot で更新する |
| ty は Dependabot のまとめ PR から外し、単独の PR にする | ty の minor 更新で新しいエラーが出ても、ほかの依存の更新を止めない |
| VS Code は ty 拡張に全面移行し、`ty.configuration` では `environment.python` だけを指定する | ルートからは venv が見つからない（2.2）。ルールまで書くと設定が 2 か所になるので、`unsound-return` と `error-on-warning` は CI（`make check`）でだけ効かせる |
| `backend/.gitignore` の mypy の行と、過去の `docs/dev-notes/` の mypy の記述は残す | 前者は GitHub の Python テンプレート由来、後者は当時の記録 |

---

## 4. 運用

- ty の Dependabot PR で CI が落ちたら、まず新しい診断を直す。直せないものは、`[tool.ty.rules]` でそのルールだけを下げ、理由をコメントに書く
- `uv add` / `uv remove` で dev 依存を変えたら、消えたグループ間の空行を手で戻し、差分を依存の行だけにする
- エディタでは `[tool.ty]` のルールが効かない。push の前に `make check` を通す
