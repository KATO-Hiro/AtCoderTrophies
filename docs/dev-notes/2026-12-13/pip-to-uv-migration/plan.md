# pip から uv への完全移行計画（backend）

**最終更新日**: 2026-12-13

**目的**: backend の依存管理を uv（`pyproject.toml` + `uv.lock`）だけにする。`requirements.txt`、その生成スクリプト、pip 向け Dependabot を廃止する。uv 本体は x.y.z で固定し、Dependabot で定期的に更新する。

**管理 issue**: #2190

---

## 0. 進み具合（2026-12-14 時点）

| 順 | PR | 内容 | 状態 |
| --- | --- | --- | --- |
| 1 | PR1（#2648） | 整理: dev 依存の一本化、uv 0.13.15（4 章） | マージ済み。本番の backend で JSON の応答を確認 |
| 2 | PR2（#2650） | 版の更新: `uv.lock` だけ（5 章） | マージ済み。マージ後の frontend の SVG は未確認 |
| 3 | 別 PR A（#2652） | エンドポイントのテストを追加（5.1） | マージ済み。テスト 26 件。Codex のレビューを 2 回受けて対応済み |
| 4 | 別 PR B（#2654） | httpx を httpx2 に切り替え（5.1） | マージ済み。Starlette の非推奨警告を pytest でエラー扱いにした |
| 5 | 別 PR C（#2655） | `pyproject.toml` の下限を lock の版まで上げる（5.1） | マージ済み。下限 16 件を更新、lock の版は変更なし |
| 6 | setup-uv の更新（#2656） | `astral-sh/setup-uv` を v7 から v10.4.2 へ。コミット SHA で固定（6 章） | マージ済み。`uv.lock` を `version-file` に使うには v8.3.0 以降が必要なため |
| 7 | PR3a（#2657） | requirements.txt の削除、Dependabot を pip から uv へ（6 章の手順 1、4、5） | マージ済み。翌日の Dependabot の初回実行は未確認 |
| 8 | PR3b | uv 本体の固定（`tools` グループ）、CI のずれ検知、`python-version` の削除（6 章の手順 2、3） | PR 作成中 |

順番の理由:

- A を先にすると、以降の PR がエンドポイントのテストに守られる
- B はテスト用の依存を変えるので、A の後にする
- C は、PR3 で Dependabot が `increase` を使い始める前に、下限を正しい起点にそろえておく

確認に使う URL（backend と frontend は別のプロジェクト）:

- backend: `https://atcoder-trophies-api.vercel.app/v1/problems_stat_api/chokudai`（4 つのキーを持つ JSON）
- frontend: `https://atcoder-trophies.vercel.app/api/v1/atcoder?username=chokudai`（SVG。frontend は本番の backend を固定で呼ぶので、backend のプレビューは frontend 経由では確認できない）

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

訂正（PR2 で判明）: Starlette 1.3.1 以降は独自の `StarletteDeprecationWarning` を使い、これは `DeprecationWarning` のフィルタでは捕まらない。実際には TestClient の httpx 非推奨の警告が出ていた（5 章、5.1 の B）。

壊れにくい理由: コードが使うのは `FastAPI`、`HTTPException`、`status`、`CORSMiddleware`、pydantic の `BaseModel` / `ConfigDict` だけで、WebSocket は使っていない。

この時点で未確認だった Vercel 上での動作、`make dev` の起動、CORS ヘッダーは、PR1 と PR2 で確認した（4 章、5 章）。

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
| uv の固定版 | 最新の 0.13.15。Vercel（0.13.9）より新しいが、PR1 のプレビューで lock を読めることを確認済み |
| dev 依存 | `[dependency-groups] dev` に一本化 |
| 本番依存から dev へ移すもの | `types-requests`、`uvicorn[standard]`（`api/main.py:228` の `__main__` でしか使わない） |
| Dependabot の PR | 毎日。minor/patch を 1 PR にまとめ、major は個別 PR |
| メジャー更新で壊れたら | 同じ PR でコードを直す。修正が大きいときだけそのパッケージを切り出す |
| 検証 | 各 PR の Vercel プレビューデプロイで確認する。URL は 0 章を参照 |
| PR2 の範囲 | `uv.lock` の更新だけ。テストの追加、httpx2、下限の引き上げ、計画書の更新は別 PR にする（5.1） |
| httpx2 | 切り替える（別 PR B） |
| エンドポイントのテスト | 追加する（別 PR A） |
| OpenTelemetry | fastapi の既定のまま（SDK も exporter も入れない） |

---

## 3. 事前確認（完了: 2026-12-13）

- [x] Vercel Dashboard → backend プロジェクト → Settings → Build and Deployment: Install Command と Build Command の上書きなし
- [x] 本番の最新デプロイのビルドログ: `Installing required dependencies from uv.lock...` を確認（1.1 を参照）

---

## 4. PR1: 整理（約 1 時間）

インストールされる版は変えない。dev 依存の置き場所と本番依存の範囲だけを変える。

**状況**: 完了。#2648 でマージ（2026-12-13）。ローカルの `make test` と `make dev`、プレビュー、本番の backend（`/v1/problems_stat_api/chokudai` が JSON を返す）を確認済み。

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
   - `/v1/problems_stat_api/chokudai` が JSON を返すこと（uvicorn を外しても動くこと）
   - 訂正: PR1 の本文では、確認先として frontend の URL（`/api/v1/atcoder?username=...`）を誤って書いていた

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
    "httpx>=0.25.0",           # 別 PR B で httpx2 に置き換える
    "brotli>=1.2.0",
    "ipython>=9.12.0",
    "types-requests>=2.31.0.2",
    "uvicorn[standard]>=0.24.0",
]
tools = ["uv==0.13.15"]  # PR3 で追加
```

下限の値は別 PR C で lock の版に合わせて上げる。

---

## 5. PR2: 版更新

**状況**: 完了。#2650 でマージ（2026-12-13）。範囲は `uv.lock` だけ（`ed0020f`、`uv lock --upgrade`）。マージ後の frontend の SVG は未確認。

### 本番に入る主な更新

| パッケージ | 前 | 後 |
| --- | --- | --- |
| fastapi | 0.141.1 | 0.168.0 |
| starlette | 0.47.3 | 1.10.0 |
| pydantic / pydantic-core | 2.11.7 / 2.33.2 | 2.14.4 / 2.50.5 |
| requests / urllib3 | 2.33.0 / 2.7.0 | 2.34.2 / 2.8.0 |
| certifi / idna | 2025.8.3 / 3.10 | 2026.11.20 / 3.22 |
| anyio | 4.10.0 | 4.16.0（sniffio は不要になり削除） |
| opentelemetry-api | なし | 1.46.1（fastapi 0.142.0 からの必須依存） |

dev 側のメジャー更新: mypy 2.4.1、ruff 0.17.7、websockets 17.4、uvicorn 0.56.0、pytest-cov 7.1.0。

### 確認したこと

- pre-release は入っていない。すべての版が requirements.txt 以上（sniffio だけは不要になって消えた）
- ruff / mypy / pytest（9 件）が成功
- Vercel と同じ uv 0.13.9 で、`sync --no-dev --frozen --no-editable --python-platform x86_64-unknown-linux-gnu` が成功し、uvicorn なしで `api.main` を import できる
- 更新前の main と更新後で、API の挙動を比べた。crud をモックし、TestClient で 5 エンドポイントの 200 / 404 / 500、存在しないルート、CORS（通常のリクエストと preflight）、`/openapi.json` を対象にした
  - **差分は `Vary` ヘッダーの追加だけ**（Starlette 1.7.0 の「Include `Vary: Origin` on all normal CORS responses」）
  - ステータス、ボディ、`Access-Control-Allow-Origin: *`、`Access-Control-Max-Age: 7200`、OpenAPI は同じ
- リリースノート
  - FastAPI 0.142〜0.168: 破壊的変更は、フォーム、リクエストボディ、`openapi_prefix` など、使っていない機能だけ
  - FastAPI 0.142.0 で OpenTelemetry に対応した。tracing / metrics / logs は既定で有効だが、SDK も exporter もないので何も記録・送信されない想定。exporter の自動設定は 0.143.0 からオプトイン（`FASTAPI_OTEL_AUTO_CONFIGURE`）
  - Starlette 1.0: 非推奨だった機能を削除。アプリは Starlette を fastapi 経由でしか使っていない
  - Pydantic 2.12〜2.14: JSON Schema のデフォルト値の扱いが変わったが、OpenAPI の比較で差分なし

### 分かった課題（5.1 へ）

- Starlette 1.10 の TestClient が `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` を出す
- 既存のテスト 9 件はほとんど crud 関数だけを試していて、エンドポイント（`response_model` のシリアライズ、404 / 500、CORS）を通っていない

### 5.1 別 PR（PR2 から切り出した作業）

PR2 は `uv.lock` の更新だけにすると決めたので、次の作業は別 PR にした。順番は 0 章の表のとおり。

#### A. エンドポイントのテストを追加する

- crud を `api.main` の名前空間でモックし、TestClient で 5 エンドポイントの 200 / 404 / 500 を確かめる
- CORS（`Access-Control-Allow-Origin: *`、preflight の `Access-Control-Max-Age: 7200`）と、存在しないルートの 404 も確かめる
- PR2 の挙動比較で使った観点を、そのままテストにする

#### B. httpx を httpx2 に切り替える

- `[dependency-groups] dev` の `httpx>=0.25.0` を httpx2 に置き換える。コードは httpx を直接 import していない
- httpx2 は Pydantic の組織が管理する httpx 0.28.1 のフォーク。PyPI のメンテナーは Starlette と同じ Kludex で、最新版は GitHub Actions の trusted publishing で公開されている（2.11〜2.15 には provenance がない）
- Starlette 1.10 の TestClient は `import httpx2` を先に試し、無いときだけ httpx に戻って警告を出す
- 完了の条件: `pytest -W error::starlette.exceptions.StarletteDeprecationWarning` が通る

#### C. `pyproject.toml` の下限を lock の版まで上げる

- 直接依存（本番と dev）の `>=` を、`uv.lock` の版にそろえる
- PR3 で Dependabot が `versioning-strategy: increase` を使い始める前に、起点をそろえておく

---

## 6. PR3: 移行（約 1.5 時間 + 翌日の Dependabot 初回実行の確認）

別々に戻せるように、2 つの PR に分けた（0 章）。

- PR3a: 手順 1、4、5（requirements.txt の削除と Dependabot の uv 化）
- PR3b: 手順 2、3（uv 本体の固定、CI のずれ検知、`python-version` の削除）

setup-uv は、`uv.lock` を `version-file` に使える v8.3.0 以降が必要なので、先に #2656 で v10.4.2 に上げた。

1. 削除: `backend/requirements.txt`、`backend/scripts/update_requirements.sh`、`Makefile` の `export-clean`
2. `pyproject.toml` に `[dependency-groups] tools = ["uv==0.13.15"]` を追加して `uv lock`
   - `default-groups` は既定の `["dev"]` のままなので、`tools` はローカルにも Vercel にも入らない
3. `.github/workflows/backend.yml` を変更する

   ```yaml
   - name: Install uv
     uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2
     with:
       version-file: ${{ github.workspace }}/backend/uv.lock   # 相対パスの基準が未確認なので絶対パスにした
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
6. ~~`docs/dev-notes/2026-07-25/open-dependabot-prs-review/plan.md` の「評価方針」にある requirements.txt の記述を、廃止済みに更新する~~ 対象外: このファイルは git の管理外だった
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
| ローカル/CI の uv（0.13.15）が書いた lock を、Vercel の uv（0.13.9）が読めない | 解消。PR1 のプレビューと本番で確認した。以後も Dependabot の uv 更新 PR ではプレビューのビルドログを確認する |
| CI で `python-version` 入力を消した後、3.12 以外が選ばれる | PR3 の CI ログで Python の版を確認する。`requires-python` の上限 `<3.13` があるので 3.12 以外は選ばれない想定 |
| `required-version` を厳密に固定して Vercel のビルドが落ちる | 設定しない（1.3） |
| Dependabot が `tools` グループの uv を更新しない | PR3 マージ後の初回実行で確認。だめなら `dev` グループへ移す |
| uv で `groups` が効かない（docs に明記なし） | 初回実行で確認。効かなければ個別 PR のまま運用 |
| setup-uv が `uv.lock` から版を読めない、またはパス基準が違う | PR3 の CI ログで `uv --version` を確認。ずれ検知のステップでも落ちる |
| uvicorn を外して Vercel が動かない | 解消。PR1 のプレビューと本番で確認した |
| Starlette が TestClient の httpx 対応を削除し、テストが壊れる | 別 PR B で httpx2 に切り替える |
| Dashboard の Install Command 上書きで builder が uv sync を飛ばす | 事前確認（3 章）で潰す |

---

## 8. 残タスク（今回の 3 PR の後）

- Renovate への移行: `.tool-versions`（uv / Python / Node / pnpm）と setup-uv の入力も自動更新できるようにし、`tools` グループとずれ検知のステップを廃止する
- ~~`astral-sh/setup-uv@v7` は README の最新例（v10.4.2）より古い~~ #2656 で v10.4.2 に更新し、コミット SHA で固定した
- ほかの GitHub Actions（`actions/checkout@v7` など。backend と frontend の workflow）も、コミット SHA で固定する（別 PR）
- backend のエラー処理の見直し（API の挙動が変わるので、uv 移行とは別の PR にする。別 PR A のエンドポイントのテストが安全網になる）
  - 「ユーザーがいない（404）」と「上流の取得に失敗した（502 など）」を分ける。現在は crud が `None` を返すと 404 になるが、`None` になるのは上流が 4xx/5xx を返したときか、接続がタイムアウトしたときだけ。上流が `[]` を返すと `ac_count_by_lang` は 200 になる
  - ルート関数ごとの `except Exception` と `isinstance(e, HTTPException)` による再送出を、例外ハンドラにまとめる
  - 404 のメッセージをそろえる（`rated_point_sum` だけ `{user} was not found.`、ほかは `Not found {user}.`）
  - `print` を `logging` に置き換える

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
