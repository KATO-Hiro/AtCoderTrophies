# backend 型チェック mypy → ty 移行計画

**作成日**: 2026-12-14
**対象**: `backend/`（FastAPI / Python 3.12 / uv）
**移行先**: [ty](https://docs.astral.sh/ty/) 1.4.0（Astral 製。2026-12 に安定版 1.x）

---

## 0. 進捗

- [x] PR① 事前整理（mypy のまま）: #2662 でマージ済み（2026-12-14）
- [x] PR② ruff ANN ルールの導入: #2663 でマージ済み（2026-12-14）
- [ ] PR③ mypy を ty に置き換え: PR 作成中。VS Code での実機確認が残っている（5.3）

---

## 1. 決定事項

| 論点                                | 決定                                                         |
| ----------------------------------- | ------------------------------------------------------------ |
| PR 構成                             | 3 PR に分ける（並行運用期間は設けない）                      |
| `disallow_untyped_defs` の代わり    | ruff の `ANN` ルールを有効にし、`ANN401` は除外する          |
| `warn_return_any` の代わり          | ty の `unsound-return` を `error` にする                     |
| warning の扱い                      | `error-on-warning = true`（warning でも CI を失敗させる）    |
| VS Code                             | ty 拡張（`astral-sh.ty`）に全面移行し、Pylance 用の設定を消す |
| Dependabot                          | ty を minor/patch グループから外し、単独 PR にする           |

Dependabot で ty を分ける理由: ty の[バージョン方針](https://docs.astral.sh/ty/reference/versioning/)では、minor リリースで新しい型エラーが出ることがある。グループのままだと、ty の新しいエラーで他の依存更新まで止まる。

---

## 2. 事前調査（2026-12-14、ty 1.4.0）

| 確認内容                                         | 結果                                                                                   |
| ------------------------------------------------ | -------------------------------------------------------------------------------------- |
| 現行コードを ty で検査                           | 0 errors / 5 warnings                                                                  |
| warning の内訳                                   | 不要な `# type: ignore` 4 件（`api/services.py:5,6,10,11`）、`deprecated` 1 件（`tests/test_endpoints.py:162`） |
| `types-requests` は必要か                        | 不要。requests 2.34.2 は `py.typed` を同梱。外しても mypy・ty ともに通る               |
| `mypy-extensions` の利用箇所                     | なし                                                                                   |
| `--select ANN` での違反                          | `ANN401` 2 件のみ（`tests/test_endpoints.py:37` の `**kwargs: Any`）                   |
| PR① の修正後                                     | mypy: Success、ty（`unsound-return` を error にした状態）: All checks passed           |
| `namespace_packages` / `explicit_package_bases` | ty では設定なしで `api.*` の import が解決できた                                       |

`deprecated` の内容: `@contextmanager` の戻り値を `Iterator[Foo]` と書くのは非推奨。`Generator[Foo]` を使う。

---

## 3. PR① 事前整理（mypy のまま）

型チェッカーに依存しない修正を先に入れる。ty 導入時の差分を設定変更だけにするため。

| コミット                                                                  | 変更                                                                          |
| ------------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| `refactor(backend): Remove unneeded type: ignore on requests imports`     | `api/services.py:5,6,10,11` の `# type: ignore` を削除                        |
| `build(backend): Drop types-requests`                                     | `uv remove --group dev types-requests`（`pyproject.toml` と `uv.lock`）       |
| `test(backend): Annotate the contextmanager helper with Generator`        | `tests/test_endpoints.py:8,163` の `Iterator` を `Generator` に変更           |

確認: `cd backend && make fmt && make lint && make test`

---

## 4. PR② ruff ANN ルールの導入

mypy の `disallow_untyped_defs` は ty にない。型注釈の漏れは ruff で検出する。

```toml
[tool.ruff.lint]
select = [
    # 既存のルールに追加
    "ANN", # flake8-annotations (replaces mypy's disallow_untyped_defs)
]
ignore = [
    "E501",
    "ANN401", # Allow typing.Any (e.g. **kwargs: Any in tests)
]
```

コミット: `build(backend): Enforce type annotations with ruff ANN rules`

確認: `cd backend && make lint`（違反 0 件の見込み）

---

## 5. PR③ mypy を ty に置き換え

### 5.1 コミット

| コミット                                                   | 変更                                                                                                  |
| ---------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| `build(backend): Replace mypy with ty`                     | `uv remove --group dev mypy mypy-extensions` → `uv add --group dev "ty>=1.4.0"`                       |
| `build(backend): Move type checker settings to tool.ty`    | `[tool.mypy]` を削除し `[tool.ty.*]` を追加（5.2）。`Makefile` の `check` を `uv run ty check` に変更 |
| `ci: Give ty its own Dependabot PR`                        | `.github/dependabot.yml` の `exclude-patterns` に `ty` を追加し、コメントを更新                       |
| `chore: Switch the VS Code type checker to ty`             | 5.3 を参照                                                                                            |
| `docs: Replace mypy with ty in agent docs`                 | `AGENTS.md:20`、`.claude/rules/backend.md:7` の mypy を ty と ruff ANN に書き換え                     |

CI（`.github/workflows/backend.yml`）は `make check` を呼ぶだけなので変更しない。

注意: `uv add` / `uv remove` は `pyproject.toml` の dev 依存リストのグループ間の空行も消す（PR① で確認）。実行後に空行を手で戻し、差分を依存の行だけにする。

### 5.2 `[tool.ty]` 設定

```toml
[tool.ty.src]
include = ["api", "tests"]

[tool.ty.rules]
# Counterpart of mypy's warn_return_any
unsound-return = "error"

[tool.ty.terminal]
error-on-warning = true
```

mypy の各設定の行き先:

| mypy                                            | ty での扱い                                                          |
| ----------------------------------------------- | -------------------------------------------------------------------- |
| `python_version = "3.12"`                       | 不要。ty は `requires-python` から 3.12 を使う                       |
| `warn_return_any`                               | `unsound-return = "error"`                                           |
| `warn_unused_configs`                           | 不要。ty は未知の設定キーをエラーにする                              |
| `disallow_untyped_defs`                         | ruff `ANN`（PR②）                                                    |
| `exclude`                                       | 不要。`src.include` で対象を `api` と `tests` に絞る                 |
| `namespace_packages` / `explicit_package_bases` | 不要（事前調査で確認済み）                                           |

`src.include` を設定に書くので、`make check` も VS Code も同じ範囲を検査する。

### 5.3 VS Code

- `.vscode/extensions.json`: `ms-python.mypy-type-checker` を `astral-sh.ty` に置き換える
- `.vscode/settings.json`: Pylance 用の `python.analysis.typeCheckingMode` と `python.analysis.extraPaths` を削除する
- ty 拡張は既定で `python.languageServer` を `"None"` にし、ホバーと補完も担当する（[公式](https://docs.astral.sh/ty/editors/)）

リポジトリのルートに `pyproject.toml` がないため、ルートから ty を動かすと次のようになる（CLI で確認）:

- `backend/.venv` を見つけられず、fastapi などの import が 16 件エラーになる。`environment.python` を指定すると 0 件になる
- `api.*` は venv に editable install されているので、venv さえ見つかれば解決できる
- `backend/pyproject.toml` の `[tool.ty]` は読まれない

そこで `settings.json` に `ty.configuration` で `environment.python` だけを指定する。`unsound-return` と `error-on-warning` はエディタでは効かず、CI（`make check`）でだけ効く。

**要確認**: VS Code の ty 拡張で、`./backend/.venv` という相対パスがワークスペースのルート基準で解決されるかを実機で確かめる（ドキュメントに記載なし）。

### 5.4 変更しないもの

- `backend/.gitignore` の `.mypy_cache/` などの行（GitHub の Python テンプレート由来）
- 過去の `docs/dev-notes/` 内の mypy の記述（当時の記録）

確認: `cd backend && make install && make fmt && make lint && make check && make test`

---

## 6. 見積もり

| PR  | 目安                                         |
| --- | -------------------------------------------- |
| ①   | 15 分                                        |
| ②   | 10 分                                        |
| ③   | 45 分（VS Code の実機確認が長引けば 1.5 時間） |
