# pip から uv への完全移行（backend）

**最終更新日**: 2026-12-14

**管理 issue**: #2190

backend の依存管理を uv（`pyproject.toml` + `uv.lock`）だけにした記録である。コードと git 履歴からは読み取れない「分かった事実」「決めたことと理由」「運用」「残っていること」をまとめる。手順とコードの詳細は、各 PR とコミットを参照。

---

## 1. 状態

移行の作業は完了した。残りは 1.1 の確認だけ。

| PR | 内容 | 状態 |
| --- | --- | --- |
| #2648 | dev 依存を `[dependency-groups] dev` に一本化、uv 0.8.4 → 0.13.15、`types-requests` と `uvicorn` を dev へ | マージ済み |
| #2650 | `uv lock --upgrade` で全依存を最新にする（lock のみ） | マージ済み |
| #2652 | エンドポイントのテスト 26 件を追加 | マージ済み |
| #2654 | httpx → httpx2、Starlette の非推奨警告をテストでエラー扱い | マージ済み |
| #2655 | `pyproject.toml` の下限を lock の版へ | マージ済み |
| #2656 | setup-uv v7 → v10.4.2（コミット SHA で固定） | マージ済み |
| #2657 | requirements.txt の削除、Dependabot を pip → uv | マージ済み |
| #2659 | uv 本体を `tools` グループで固定、CI で版のずれを検知、CI の `python-version` を削除 | マージ済み。CI で uv 0.13.15 と CPython 3.12.16 を確認 |

### 1.1 未確認の項目

- [ ] Dependabot（uv）の初回実行。GitHub → Insights → Dependency graph → Dependabot で次を確かめる
  - `pyproject.toml` と `uv.lock` を検出している
  - `tools` グループの `uv` が更新対象になっている（ならなければ `uv==x.y.z` を `dev` グループへ移す）
  - minor / patch が 1 つの PR にまとまる
- [ ] pip の Dependabot PR が閉じている（閉じていなければ手動で閉じる）
- [ ] PR2（#2650）マージ後の frontend の SVG（4.2 の URL）

---

## 2. 分かった事実

### 2.1 Vercel

- Python builder は、`pyproject.toml` があれば `requirements.txt` を読まない。`uv.lock` があれば `uv sync --no-dev --frozen --no-editable` でインストールする（vercel/vercel の `packages/python` と `packages/python-analysis` のソースで確認、2026-12-13）
  - 移行前に Dependabot（pip）が requirements.txt へ入れた更新は、本番に反映されていなかった。当時は 36 件中 29 件で、本番（uv.lock）の方が古かった
- ビルドログには `Installing required dependencies from uv.lock...` と出る。`uv sync` という文字列は、失敗したときしか出ない
- Dashboard で Install Command や Build Command を上書きすると、builder は `uv sync` を実行しない（2026-12-13 時点で上書きなし）
- uv の版は指定できない。ビルドイメージの uv を使う（2026-12-13 は 0.13.9）。0.9.25 未満はエラーになる
- `[tool.uv] required-version` を `==` で固定すると、Vercel の uv が別の版のときにビルドが失敗する
- Python は `.python-version` > `requires-python` の順で選び、major.minor しか見ない。`backend/.python-version` は `.gitignore` で除外されているので、Vercel は `requires-python` から 3.12 を選ぶ
- frontend は本番の backend の URL を固定で呼ぶ。backend のプレビューは、frontend 経由では確かめられない

### 2.2 uv、setup-uv、Dependabot

- uv は 0.x なので、minor 版でも破壊的変更が入る。0.8.4 → 0.13.15 で影響したのは、`tool.uv.dev-dependencies` の非推奨化（0.8.18）だけだった。lock の形式は `version = 1`、`revision = 5` のまま
- uv 0.13.15 で書いた lock を、Vercel の 0.13.9 で読めることを確認した
- setup-uv が `uv.lock` を `version-file` に使えるのは v8.3.0 以降。相対パスの基準は文書化されていないので、`${{ github.workspace }}` からの絶対パスで指定している
- Dependabot は `.tool-versions` も、setup-uv の `version` 入力も更新しない

### 2.3 FastAPI、Starlette、テスト

- fastapi 0.142.0 から `opentelemetry-api` が必須依存になった。SDK と exporter がないので、何も記録・送信しない（exporter の自動設定は 0.143.0 からオプトイン）
- Starlette 1.7.0 から、CORS の応答に `Vary` ヘッダーが付く。PR2 の前後で API を比べた差分は、これだけだった
- Starlette は独自の `StarletteDeprecationWarning` を使う。`DeprecationWarning` のフィルタでは捕まらない
- httpx2 は、Pydantic の組織が管理する httpx 0.28.1 のフォーク。PyPI のメンテナーは Starlette と同じ Kludex。2.11〜2.15 には provenance がなく、最新版は trusted publishing で公開されている
- API の 404 は「ユーザーがいない」ではなく「上流の取得に失敗した」に近い（5 章のエラー処理を参照）

---

## 3. 決定事項と理由

| 決定 | 理由 |
| --- | --- |
| 依存の正本は `pyproject.toml` と `uv.lock`。requirements.txt は廃止 | Vercel も CI も `uv.lock` を使う |
| x.y.z の固定は `uv.lock` が担う。`pyproject.toml` は `>=` の下限にし、Dependabot（`increase`）が上げる | 推移的依存まで固定でき、宣言はテスト済みの版を下限にできる |
| Dependabot は毎日実行。minor / patch は 1 つの PR、major と uv 本体は個別の PR | PR の数を減らす。uv 本体の PR では `.tool-versions` も直す必要がある |
| uv 本体は `tools` グループ（既定ではインストールされない）に `uv==x.y.z` で固定し、CI は `uv.lock` からその版を読む | Dependabot で更新でき、ローカルにも Vercel にも入らない |
| `.tool-versions` とのずれは CI で失敗させる | Dependabot は `.tool-versions` を更新しない |
| `required-version` は設定しない | Vercel のビルドが落ちる（2.1） |
| Python は 3.12 のまま。指定は `requires-python` に一本化し、`.python-version` はローカル専用 | Vercel と同じ場所で指定する |
| dev 依存は `[dependency-groups] dev` に一本化 | uv 公式の推奨。Vercel は `--no-dev` で除外する |
| `types-requests` と `uvicorn` は dev 依存 | 実行時には不要（uvicorn は `make dev` でしか使わない） |
| GitHub Actions は、コミット SHA と版のコメントで固定する | タグの付け替えによる供給網攻撃を防ぐ。Dependabot が SHA とコメントを更新する |
| テスト用の依存は httpx2。Starlette の非推奨警告はテストでエラーにする | Starlette が httpx 対応を削除する前に、CI で気付ける |
| OpenTelemetry は fastapi の既定のまま | SDK がなければ何もしない |
| PR は目的ごとに分け、lock を更新する PR には他の変更を混ぜない | 問題が起きたとき、原因を切り分けて戻しやすい |

見送ったこと:

- Renovate の導入: 残タスクにした（5 章）
- uv を Vercel の版（0.13.9）に合わせること: Vercel は予告なく版を上げるので、追従できない。新しい版で書いた lock を古い版で読めることは確認した
- テストで整数の型（`3000 == 3000.0`）まで確かめること: pydantic の `int` フィールドでは起きにくく、テストが読みにくくなる

---

## 4. 運用

### 4.1 uv 本体の更新

1. Dependabot が `uv==x.y.z` を上げる個別 PR を出す
2. CI の「Check uv version consistency」が失敗する
3. その PR のブランチで、`.tool-versions` の uv を同じ版にして push する
4. CI が通ったらマージし、ローカルで `mise install` を実行する

手で push した PR は、Dependabot が以後 rebase しないので、早めにマージする。

### 4.2 backend のデプロイの確認

- ビルドログ: `Installing required dependencies from uv.lock...` が出ている
- backend: `https://atcoder-trophies-api.vercel.app/v1/problems_stat_api/chokudai` が、4 つのキーを持つ JSON を返す
- frontend: `https://atcoder-trophies.vercel.app/api/v1/atcoder?username=chokudai` が SVG を返す（本番の backend を通る）

### 4.3 ローカル環境

- mise が古いと、uv のインストール時に sigstore の検証で失敗することがある（2026.11.12 で発生し、2026.12.7 への更新で解消した）

---

## 5. 残タスク

- Renovate への移行: `.tool-versions`（uv / Python / Node / pnpm）と GitHub Actions も自動で更新できるようにし、`tools` グループと CI のずれ検知を廃止する
- ほかの GitHub Actions（`actions/checkout@v7` など、backend と frontend の workflow）もコミット SHA で固定する
- backend のエラー処理の見直し（API の挙動が変わるので、uv 移行とは別の PR にする。#2652 のエンドポイントのテストが安全網になる）
  - 「ユーザーがいない（404）」と「上流の取得に失敗した（502 など）」を分ける。現在は crud が `None` を返すと 404 になるが、`None` になるのは上流が 4xx / 5xx を返したときか、接続がタイムアウトしたときだけ。上流が `[]` を返すと、`ac_count_by_lang` は 200 を返す
  - ルート関数ごとの `except Exception` と `isinstance(e, HTTPException)` による再送出を、例外ハンドラにまとめる
  - 404 のメッセージをそろえる（`rated_point_sum` だけ `{user} was not found.`、ほかは `Not found {user}.`）
  - `print` を `logging` に置き換える

---

## 6. 参照（公式）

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
