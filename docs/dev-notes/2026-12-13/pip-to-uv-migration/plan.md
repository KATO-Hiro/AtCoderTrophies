# pip から uv への完全移行計画（backend）

**最終更新日**: 2026-12-13

**目的**: backend の依存管理を uv（`pyproject.toml` + `uv.lock`）だけにする。`requirements.txt`、その生成スクリプト、pip 向け Dependabot を廃止する。uv 本体は x.y.z で固定し、Dependabot で定期的に更新する。

---

## 1. 調査結果

### 1.1 本番（Vercel）は既に uv.lock を使っている

Vercel の Python builder（vercel/vercel `main`、2026-12-13 時点）のソースで確認した。

- `packages/python-analysis/src/manifest/package.ts` の manifest 探索順は `pyproject.toml` > `Pipfile.lock` > `Pipfile` > `requirements*.txt`。最初に見つかった 1 つだけを使う。**`pyproject.toml` があると `requirements.txt` は読まれない**
- `uv.lock` は `pyproject.toml` の隣にあれば最優先になる（`packages/python/src/install.ts` の `detectInstallSource`）
- インストールコマンド（`packages/python/src/uv.ts`）: `uv sync --active --no-dev --link-mode hardlink --frozen --no-editable`
  - `--no-dev`: `[dependency-groups] dev` と `[tool.uv] dev-dependencies` は入らない
  - extras（`[project.optional-dependencies]`）は指定されないので入らない
  - `--frozen`: lock が `pyproject.toml` より古くても、ビルドは失敗せず lock の版をそのまま入れる
- Dashboard で Install Command / Build Command を上書きしていると、builder は `uv sync` を実行しない

**結論**: Dependabot（pip）が `requirements.txt` に入れてきた更新は本番に反映されていない。本番は古い `uv.lock` の版で動いている。

**本番のビルドログで確認済み（2026-12-13）**:

```text
Using Python 3.12 from pyproject.toml
Using uv 0.13.9
Installing required dependencies from uv.lock...
```

ログに `uv sync` という文字列は出ない。builder は内部で `uv sync` を実行するが、コマンドを表示するのは失敗したとき（`Failed to run "..."`）だけである。

### 1.2 requirements.txt と uv.lock の差

全 36 件中 29 件で `uv.lock` の方が古い。主なもの:

| パッケージ | uv.lock（本番） | requirements.txt |
| --- | --- | --- |
| starlette | 0.47.3 | 1.6.0 |
| pydantic / pydantic-core | 2.11.7 / 2.33.2 | 2.13.5 / 2.48.0 |
| uvicorn | 0.35.0 | 0.53.0 |
| mypy | 1.20.1 | 2.3.1 |
| websockets | 15.0.1 | 17.1 |
| certifi | 2025.8.3 | 2026.10.19 |
| requests | 2.33.0 | 2.34.2 |

### 1.2.1 メジャー更新の試算（2026-12-13）

scratchpad に backend をコピーし、`fastapi` を `>=0.141.1` にしてから `uv lock --upgrade` を実行した。リポジトリは変更していない。

| パッケージ | 本番（uv.lock） | 試算結果 | 本番に入るか（PR1 後） |
| --- | --- | --- | --- |
| starlette | 0.47.3 | 1.10.0 | 入る |
| fastapi | 0.141.1 | 0.168.0 | 入る |
| pydantic / pydantic-core | 2.11.7 / 2.33.2 | 2.14.4 / 2.50.5 | 入る |
| mypy | 1.20.1 | 2.4.1 | 入らない（dev） |
| ruff | 0.12.11 | 0.17.7 | 入らない（dev） |
| websockets / uvicorn | 15.0.1 / 0.35.0 | 17.4 / 0.56.0 | 入らない（dev。uvicorn を PR1 で移すため） |
| httpx / pytest-cov | 0.28.1 / 6.2.1 | 0.29.0 / 7.1.0 | 入らない（dev） |

結果: `ruff format --check`、`ruff check`、`mypy`、`pytest`（9 件）がすべて成功。`-W error::DeprecationWarning -W error::PendingDeprecationWarning` でも成功。

壊れにくい理由: コードが使うのは `FastAPI`、`HTTPException`、`status`、`CORSMiddleware`、pydantic の `BaseModel` / `ConfigDict` だけで、WebSocket は使っていない。

未確認: Vercel 上での動作、`make dev` の起動と reload、実際の CORS ヘッダー。PR2 のプレビューとローカル起動で確認する。PR2 の時点では版がさらに進んでいる可能性があるため、同じチェックをやり直す。

### 1.3 uv 本体の版

| 場所 | 現在の版 | 決まり方 |
| --- | --- | --- |
| ローカル（mise） | 0.8.4 | `.tool-versions` |
| CI（setup-uv） | 最新（0.13.15） | `version` 未指定。`required-version` も無いので最新が入る |
| Vercel | 0.13.9（2026-12-13 のビルドログ） | 制御不可。ビルドイメージの `/usr/local/bin/uv` を使い、予告なく更新される。builder 同梱は `UV_VERSION = '0.13.5'`、`MIN_UV_VERSION = '0.9.25'` 未満はエラー |

- uv の最新は 0.13.15（2026-12-12）
- builder は `[tool.uv] required-version` を読まない。ただし uv 自体が実行時に検査するので、**`required-version = "==0.13.15"` のように固定すると、Vercel のイメージの uv が古い場合にビルドが失敗する**。`required-version` は設定しない
- Dependabot は `.tool-versions` も setup-uv の `version` 入力も更新しない
- setup-uv は `version-file` で `uv.lock` や `pyproject.toml` の依存から uv の版を読める

### 1.3.1 uv 0.8.4 → 0.13.15 の破壊的変更（2026-12-13 調査）

uv の方針では、minor で破壊的変更、patch でバグ修正や改善を入れる。`uv.lock` のスキーマ版は公開 API の一部で、上がるのは minor だけ。0.9.0〜0.13.0 の「Breaking changes」全項目と、0.8.5〜0.13.15 の patch の挙動変更を CHANGELOG で確認した。

| 判定 | 項目 | 対応・確認結果 |
| --- | --- | --- |
| 影響あり | 0.8.18 `tool.uv.dev-dependencies` の非推奨化 | PR1 で削除。警告が消えたことを確認 |
| 確認済み | 0.13.10 `--locked` 時に lock と依存の整合を検証 | 0.13.15 で `uv sync --locked` が成功 |
| 確認済み | 0.12.0 未対応のアーカイブ形式の拒否、0.13.0 tar-codec、0.8.6 / 0.11.25 / 0.11.28 の ZIP・tar 検証の強化 | 0.13.15（macOS）と 0.13.9（Linux 向け）で、lock の全パッケージのインストールが成功 |
| 確認済み | lock の書き方の変更（marker の整理など） | 0.13.15 で再 lock しても差分なし（`version = 1`、`revision = 5`） |
| 確認済み | Vercel（0.13.9）が 0.13.15 の lock を読めるか | 0.13.9 で `sync --no-dev --frozen --no-editable --python-platform x86_64-unknown-linux-gnu` が成功 |
| 確認済み | 0.11.0 TLS 検証の実装変更（rustls-platform-verifier） | ローカルの 0.13.15 で PyPI からの取得が成功。CI は既に最新の uv で通っている |
| PR2 で確認 | 0.12.0 pre-release より stable を優先 | `uv lock --upgrade` の差分で確認 |
| ローカルで確認 | 0.12.0 `uv run` が渡したスクリプトを基準にプロジェクトを探す | `make dev`（`uv run python api/main.py`）の起動で確認 |
| 影響なし | 上記以外（Docker イメージ、`uv venv`、index、`uv build`、`uv tool`、Windows、PyPy など） | 使っていない |

0.13.0 でキャッシュ形式が変わったので、更新後の初回は CI と Vercel のインストールが遅くなる可能性がある。

### 1.4 Python の版

- Vercel: `.python-version` が `requires-python` より優先。major.minor しか見ない（`3.12.11` と書いても `3.12` 扱い）。対応は 3.12（既定）/ 3.13 / 3.14
- `backend/.python-version` は `backend/.gitignore:88`（pyenv の節）で除外され、リポジトリに入っていない。そのため Vercel は `requires-python = ">=3.12, <3.13"` から 3.12 を選んでいる（ビルドログ `Using Python 3.12 from pyproject.toml`）
- 現在の指定は `requires-python`（Vercel）、setup-uv の `python-version: "3.12"`（CI）、`.tool-versions` の `python 3.12`（ローカルの mise）の 3 か所。ローカルの実体は 3.12.11

### 1.5 pyproject.toml の dev 依存が 3 か所に分散

- `[project.optional-dependencies] dev`（`make install` が `--extra dev` で入れている）
- `[tool.uv] dev-dependencies`（uv 公式で非推奨。`[dependency-groups] dev` と合算される）
- `[dependency-groups] dev`

---

## 2. 決定事項

| 項目 | 決定 |
| --- | --- |
| 目標の版 | `uv lock --upgrade` で全部最新。requirements.txt と uv.lock のどちらよりも新しくなる |
| PR 分割と順序 | 3 PR: **整理 → 版更新 → 移行**（Dependabot を切り替える時点で lock を最新にしておき、PR が溜まるのを防ぐ） |
| uv 本体の固定 | `[dependency-groups] tools = ["uv==x.y.z"]` を置き、Dependabot（uv）で更新する。CI は setup-uv の `version-file` で `uv.lock` から読む |
| `.tool-versions` とのずれ | CI で検知して失敗させる。Dependabot の PR に `.tool-versions` の修正を push してからマージする |
| 直接依存の固定 | x.y.z の固定は `uv.lock` に任せる。`pyproject.toml` は `>=` 下限とし、Dependabot の `versioning-strategy: increase` で下限を上げ続ける |
| Python | `3.12` のまま。`requires-python` に一本化する。CI の `python-version` 入力を消し、uv に `requires-python` から選ばせる。`.python-version` は gitignore のまま（ローカル専用） |
| uv の固定版 | 最新の 0.13.15。Vercel（0.13.9）より新しいので、lock を Vercel 側で読めるかを PR1 のプレビューで確認する |
| dev 依存 | `[dependency-groups] dev` に一本化 |
| 本番依存から dev へ移すもの | `types-requests`、`uvicorn[standard]`（`api/main.py:228` の `__main__` でしか使わない） |
| Dependabot の PR | 毎日。minor/patch を 1 PR にまとめ、major は個別 PR |
| メジャー更新で壊れたら | 同じ PR でコードを直す。修正が大きいときだけそのパッケージを切り出す |
| 検証 | 各 PR の Vercel プレビューデプロイで確認する |

---

## 3. 事前確認（完了: 2026-12-13）

- [x] Vercel Dashboard → backend プロジェクト → Settings → Build and Deployment: Install Command と Build Command の上書きなし
- [x] 本番の最新デプロイのビルドログ: `Installing required dependencies from uv.lock...` を確認（1.1 を参照）

---

## 4. PR1: 整理（約 1 時間）

インストールされる版は変えない。dev 依存の置き場所と本番依存の範囲だけを変える。

**状況（2026-12-13）**: ブランチ `#2190` で手順 1〜5 をコミット済み。残りは、ローカルでの `mise install`・`make test`・`make dev`、push、プレビュー確認。

| コミット | 内容 |
| --- | --- |
| `a4a0307` | uv 0.8.4 → 0.13.15（lock は差分なし） |
| `000f406` | dev 依存を `[dependency-groups] dev` に一本化、`make install` を `uv sync --locked` に |
| `cafcb3a` | `types-requests` と `uvicorn[standard]` を dev へ。本番の依存は 15 パッケージになった |
| `86784eb` | `fastapi==0.141.1` → `fastapi>=0.141.1` |
| `2fa88f1` | Dependabot（pip）の新規 PR を停止 |

各コミットで lock の版が変わっていないこと、ruff・mypy・pytest（9 件）が通ることを確認した。Vercel と同じ uv 0.13.9 でも、`--no-dev --frozen` でインストールでき、uvicorn なしで `api.main` を import できた。

1. `.tool-versions` の uv を `0.13.15` に上げ、`mise install` を実行する（以降の lock は最新の uv で書く）
2. `pyproject.toml` を編集する
   - `[project.optional-dependencies]` と `[tool.uv]` を削除する
   - dev 依存を `[dependency-groups] dev` にまとめる。下限が重複するものは高い方を採る（`httpx>=0.25.0`）
   - `types-requests` と `uvicorn[standard]` を `dependencies` から `dev` へ移す
   - `fastapi==0.141.1` を `fastapi>=0.141.1` にする
3. `Makefile` の `install` を `uv sync --locked` にする（`--extra dev` は extras が無くなるので使えない。dev グループは既定で入る）
4. `uv lock`（`--upgrade` なし）を実行し、`git diff uv.lock | grep -E '^[-+]version'` が空であることを確認する（版が変わっていないこと）
5. `.github/dependabot.yml` の pip に `open-pull-requests-limit: 0` を付け、効果の無い requirements.txt 向け PR を止める
6. `make fmt && make lint && make check && make test`
7. プレビューデプロイで確認する
   - ビルドログで `uv.lock` から入っていること（uv 0.13.15 が書いた lock を Vercel の uv が読めること）
   - `/api/v1/atcoder?username=chokudai&theme=default` が SVG を返すこと（uvicorn を外しても動くこと）

`pyproject.toml` の完成形（PR3 の `tools` を含む）:

```toml
[project]
dependencies = [
    "fastapi>=0.141.1",
    "pydantic>=2.5.0",
    "requests>=2.31.0",
    "typing-extensions>=4.7.1",
    "urllib3>=2.7.0,<3.0.0",
]

[dependency-groups]
dev = [
    "ruff>=0.1.0",
    "mypy>=1.20.1",
    "mypy-extensions>=1.1.0",
    "pytest>=9.0.3",
    "pytest-cov>=6.2.1",
    "pytest-recording>=0.13.4",
    "pytest-watch>=4.2.0",
    "vcrpy>=8.2.1,<9.0.0",
    "httpx>=0.25.0",
    "brotli>=1.2.0",
    "ipython>=9.12.0",
    "types-requests>=2.31.0.2",
    "uvicorn[standard]>=0.24.0",
]
tools = ["uv==0.13.15"]  # PR3 で追加
```

下限の値は PR2 で lock の版に合わせて上げる。

---

## 5. PR2: 版更新（1〜3 時間。メジャー更新の修正量による）

1. `uv lock --upgrade`
2. 全パッケージで lock の版が requirements.txt 以上になったことを確認する（requirements.txt は PR3 で消すので、ここが最後の照合）

   ```bash
   cd backend && python3 - <<'EOF'
   import tomllib
   from packaging.version import Version
   lv = {p["name"].lower().replace("_", "-"): p["version"] for p in tomllib.load(open("uv.lock", "rb"))["package"]}
   for line in open("requirements.txt"):
       n, v = line.strip().split("==")
       l = lv.get(n.lower().replace("_", "-"))
       if l is None or Version(l) < Version(v):
           print(f"NG {n}: lock={l} req={v}")
   EOF
   ```

3. `pyproject.toml` の直接依存の下限を lock の版に上げる（`increase` 運用の初期値）
4. `make fmt && make lint && make check && make test`。壊れたら同じ PR で直す。重点的に見るもの:
   - starlette 0.47 → 1.x（FastAPI 0.141 との組み合わせ）
   - mypy 1 → 2（新しい型エラー）
   - pydantic 2.13 と pydantic-core の組み合わせ
   - websockets 15 → 17、uvicorn 0.53（`make dev` の起動と reload）
   - requests / urllib3 の更新後も VCR カセットの再生が通ること
5. プレビューデプロイで 4.7 と同じ確認をする。CORS とレスポンスヘッダーも見る

---

## 6. PR3: 移行（約 1.5 時間 + 翌日の Dependabot 初回実行の確認）

1. 削除: `backend/requirements.txt`、`backend/scripts/update_requirements.sh`、`Makefile` の `export-clean`
2. `pyproject.toml` に `[dependency-groups] tools = ["uv==0.13.15"]` を追加して `uv lock`
   - `default-groups` は既定の `["dev"]` のままなので、`tools` はローカルにも Vercel にも入らない
3. `.github/workflows/backend.yml` を変更する

   ```yaml
   - name: Install uv
     uses: astral-sh/setup-uv@v7
     with:
       version-file: backend/uv.lock   # パスの基準（リポジトリルートか working-directory か）を要確認
       enable-cache: true
       working-directory: backend
       # python-version は削除。uv が requires-python（>=3.12, <3.13）から 3.12 を選ぶ

   - name: Check uv version consistency
     working-directory: backend
     run: |
       lock_uv=$(uv export --only-group tools --no-hashes --frozen | sed -n 's/^uv==\([0-9.]*\).*/\1/p')
       mise_uv=$(awk '$1 == "uv" { print $2 }' ../.tool-versions)
       ci_uv=$(uv --version | awk '{ print $2 }')
       echo "uv.lock=$lock_uv .tool-versions=$mise_uv runner=$ci_uv"
       test -n "$lock_uv" && [ "$lock_uv" = "$mise_uv" ] && [ "$lock_uv" = "$ci_uv" ]
   ```

4. `.github/dependabot.yml` の pip を uv に置き換える

   ```yaml
   - package-ecosystem: "uv"
     directory: "/backend"
     schedule:
       interval: "daily"
     versioning-strategy: increase
     groups:
       minor-and-patch:
         patterns: ["*"]
         exclude-patterns: ["uv"]   # uv の更新は個別 PR にし、ずれ検知の失敗がまとめ PR を止めないようにする
         update-types: ["minor", "patch"]
   ```

5. 開いている pip の Dependabot PR を閉じる（requirements.txt の削除で自動で閉じなければ手動で）
6. `docs/dev-notes/2026-07-25/open-dependabot-prs-review/plan.md` の「評価方針」にある requirements.txt の記述を、廃止済みに更新する
7. `make fmt && make lint && make check && make test`、プレビューデプロイで 4.7 と同じ確認
8. マージ後、GitHub → Insights → Dependency graph → Dependabot で初回実行のログを見る
   - uv エコシステムが `pyproject.toml` と `uv.lock` を検出していること
   - `tools` グループの `uv` が更新対象になっていること（ならなければ `uv==x.y.z` を `dev` グループへ移す）
   - minor/patch がまとめ PR になること

補足: リモートには既に `dependabot/uv/backend/urllib3-2.8.0` ブランチがある。`dependabot.yml` に uv の設定がなくても、Dependabot は `uv.lock` を検出している（セキュリティ更新の可能性が高い。未確認）。

### uv の更新が来たときの運用

1. Dependabot が `uv==x.y.z` を上げる個別 PR を出す
2. CI の「Check uv version consistency」が失敗する
3. その PR のブランチで `.tool-versions` の uv を同じ版にして push する
4. CI が通ったらマージし、ローカルで `mise install`

手で push した PR は Dependabot が以後 rebase しないので、早めにマージする。

---

## 7. リスクと対策

| リスク | 対策 |
| --- | --- |
| ローカル/CI の uv（0.13.15）が書いた lock を、Vercel の uv（0.13.9）が読めない | 0.13.9 でのインストールはローカルで確認済み（1.3.1）。PR1 のプレビューで最終確認する。読めなければ固定版を 0.13.9 に下げる。以後も Dependabot の uv 更新 PR ではプレビューのビルドログを確認する |
| CI で `python-version` 入力を消した後、3.12 以外が選ばれる | PR3 の CI ログで Python の版を確認する。`requires-python` の上限 `<3.13` があるので 3.12 以外は選ばれない想定 |
| `required-version` を厳密に固定して Vercel のビルドが落ちる | 設定しない（1.3） |
| Dependabot が `tools` グループの uv を更新しない | PR3 マージ後の初回実行で確認。だめなら `dev` グループへ移す |
| uv で `groups` が効かない（docs に明記なし） | 初回実行で確認。効かなければ個別 PR のまま運用 |
| setup-uv が `uv.lock` から版を読めない、またはパス基準が違う | PR3 の CI ログで `uv --version` を確認。ずれ検知のステップでも落ちる |
| uvicorn を外して Vercel が動かない | PR1 のプレビューで確認。必要なら `dependencies` に戻す |
| Dashboard の Install Command 上書きで builder が uv sync を飛ばす | 事前確認（3 章）で潰す |

---

## 8. 残タスク（今回の 3 PR の後）

- Renovate への移行: `.tool-versions`（uv / Python / Node / pnpm）と setup-uv の入力も自動更新できるようにし、`tools` グループとずれ検知のステップを廃止する
- `astral-sh/setup-uv@v7` は README の最新例（v10.4.2）より古い。github-actions 向け Dependabot の PR 状況を確認する

---

## 参照（公式）

- Vercel changelog: <https://vercel.com/changelog/python-package-manager-uv-is-now-available-for-builds-with-zero>
- Vercel Python runtime: <https://vercel.com/docs/functions/runtimes/python>
- Vercel Python version: <https://vercel.com/docs/functions/runtimes/python/python-version>
- Vercel Python builder のソース: <https://github.com/vercel/vercel/tree/main/packages/python/src>、<https://github.com/vercel/vercel/tree/main/packages/python-analysis/src/manifest>
- uv settings（`required-version` / `dev-dependencies` / `default-groups`）: <https://docs.astral.sh/uv/reference/settings/>
- uv のバージョン方針: <https://docs.astral.sh/uv/reference/policies/versioning/>
- uv CHANGELOG: <https://github.com/astral-sh/uv/blob/main/CHANGELOG.md>、<https://github.com/astral-sh/uv/tree/main/changelogs>
- uv dependencies / sync / export: <https://docs.astral.sh/uv/concepts/projects/dependencies/>、<https://docs.astral.sh/uv/concepts/projects/sync/>、<https://docs.astral.sh/uv/concepts/projects/export/>
- setup-uv: <https://github.com/astral-sh/setup-uv>、<https://github.com/astral-sh/setup-uv/blob/main/docs/advanced-version-configuration.md>
- Dependabot options reference: <https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference>
