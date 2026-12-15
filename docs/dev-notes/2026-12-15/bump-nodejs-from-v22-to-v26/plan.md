# Node.js 22 → 26 の移行調査

Node.js 22 → 24 LTS → 26 LTS の順に進める案。主要依存のバージョン指定は両方を許容しているため、現行のロックファイルで検証を始められる。Node.js 23 と 25 は EOL のため、リリースノートで変更を確認する。[Node.js のサポート状況](https://nodejs.org/en/about/previous-releases)

## 現状と依存関係

- mise は Node.js 22.19.0、frontend CI は 22.x。frontend の `engines.node` は 22.18+、24.11+、26+ を許容する。Vercel では `engines.node` がプロジェクト設定に優先するため、ビルドと Function の実バージョンを確認してから基準を取る。[Vercel の Node.js バージョン設定](https://vercel.com/docs/functions/runtimes/node-js/node-js-versions)
- Next.js 16.5.1、Vite+ 1.10.0、Vitest 5.1.2、pnpm 12.29.0 のバージョン要件は 24・26 と両立する。ロックファイルの `@types/node` は 26.6.12。24 を検証する間は、型定義が許容する API の実行可否を Node.js 24 上で確認する。[Next.js リリースノート](https://nextjs-changelog.vercel.app/) · [Vite+ の Test ガイド](https://viteplus.dev/guide/test) · [pnpm の互換表](https://pnpm.io/installation)
- macOS の Node.js 26.13.1 では、Next.js のパッケージメタデータの読み取り、`sharp` 0.35.6 のロード、`ts-node` 10.9.2 の CLI 起動を確認した。Linux でのクリーンインストールと本番ビルド、実行時の API 疎通は未検証。ネイティブ依存はクリーンインストールで確認する。[sharp のインストールガイド](https://sharp.pixelplumbing.com/install/)

## 破壊的変更と確認箇所

| Node.js | 変更と確認箇所 |
| --- | --- |
| 23 | `require(esm)` の既定有効化など、モジュール読み込みが変わった。Markdown 処理の `unified`、remark、rehype は `/about` の本番ビルドと表示で確認する。[23.0.0 リリースノート](https://nodejs.org/en/blog/release/v23.0.0) |
| 24 | OpenSSL 3.5 で古い鍵と暗号方式に対する制約が強まり、`fetch` の検証も厳格化された。トロフィー API がバックエンドへ HTTPS 接続できることを確認する。公式 macOS バイナリは macOS 13.5 以上が必要。[22 → 24 公式移行ガイド](https://nodejs.org/ja/blog/migrations/v22-to-v24) |
| 25 | `SlowBuffer`、`fs.F_OK` などの旧 API が削除され、Corepack の同梱が終了した。確認した旧 API の直接利用は frontend ソースに見つからず、CI の pnpm は `pnpm/action-setup` が供給している。クリーンインストールとビルドで推移依存を確認する。[25.0.0 リリースノート](https://nodejs.org/en/blog/release/v25.0.0) |
| 26 | Undici 8 に更新され、Vercel Functions の `fetch` は接続先と HTTP/2 を交渉する。現行コードは `statusText` に依存していない。通信例外を `null` に変換するため、接続失敗が 404 として現れ得る。Preview では既知ユーザーで 200 と SVG 本文、不存在ユーザーで 404 を確認する。`writeHeader()` や旧 `_stream_*` モジュールの直接利用は frontend ソースに見つからなかった。[26.0.0 リリースノート](https://nodejs.org/en/blog/release/v26.0.0) · [Vercel の HTTP/2 説明](https://vercel.com/docs/functions/runtimes/node-js/advanced-node-configuration#http2-for-fetch-on-node-js-26) |

## UI の確認

MUI Material 7.3.9 と Lab 7.0.0-beta.17 はロックファイル上で Node.js 14 以上を許容し、React 19 が peer dependency の範囲に入る。現行バージョンを固定して検証を始める。アプリは `_document.tsx` で Emotion の CSS を抽出し、`_app.tsx` で同じキャッシュを使って描画する。ビルドの成功に加え、初期 HTML とブラウザでのハイドレーションを確認する。[MUI の Pages Router 統合ガイド](https://mui.com/material-ui/integrations/nextjs/#pages-router) · [MUI のサーバーレンダリングガイド](https://mui.com/material-ui/guides/server-rendering/)

- 現行環境でも、初回表示でレイアウトが一瞬歪むという報告がある。移行前に該当するページと再現条件を記録する。24 と 26 の Preview で `/` と `/about` を同じ条件でハードリロードし、歪む箇所や表示が落ち着くまでの時間に悪化がないか比較する。初期 HTML の Emotion の `style[data-emotion]` と、ブラウザコンソールのハイドレーションエラーも確認する。現行の歪みの原因は未調査。
- トップページで既知のユーザー名を入力してトロフィーを表示し、テーマを切り替える。フォームの操作、SVG の取得と DOMPurify を通した描画まで確認する。API の正常系・404 は別途リクエストで確認する。

## 段階的な移行案

1. **Node.js 22 の基準を記録する。** 現行の Vercel は Node.js 22。トロフィー API の正常系・404・`Content-Type`・`Cache-Control` と、初回表示でレイアウトが歪む条件を記録する。
2. **CI で 22 と 24 を比較する。** 24.11 以上の 24 LTS を追加し、`pnpm install --frozen-lockfile`、`pnpm check`、`pnpm test`、`pnpm build` を実行する。Vercel Preview で Node.js 24 を使うことを確認し、`/about` とトロフィー API を検証する。
3. **CI と Preview で 24 と 26 を比較する。** 26 LTS で同じ項目を検証する。成功後に `.tool-versions`、frontend CI、`engines.node`、`AGENTS.md`、`docs/CONTRIBUTING.md` を揃える。Vercel 側で対象のビルドと Function が 26 で動くことを確認し、切り替え直後の 404・5xx と外部 API への通信エラーを確認する。

NoviSteps は 22 → 24 と 24 → 26 を別 PR で実施している。CI、開発環境、`engines`、型定義、Vercel の設定を段階ごとに照合する進め方を参考にした。Docker、SvelteKit、Prisma の変更は NoviSteps の構成に固有。[NoviSteps PR #3125](https://github.com/AtCoder-NoviSteps/AtCoderNoviSteps/pull/3125) · [NoviSteps PR #4264](https://github.com/AtCoder-NoviSteps/AtCoderNoviSteps/pull/4264)

## 22 → 24 の検証記録

- 現行の Vercel 本番では、`semiexp` で 200、SVG 本文、`Content-Type: image/svg+xml`、`Cache-Control: public, max-age=86400` を確認した。不在のユーザー名では 404 と `Cache-Control: public, max-age=0, must-revalidate` を確認した。
- macOS の新規作業ディレクトリで Node.js 22.22.0 と 24.13.1 を検証した。両方とも pnpm 12.29.0 で frozen lockfile インストール、本番ビルド、フォーマットと lint のチェック、単体テスト6件が成功した。
- GitHub Actions の frontend ジョブは Node.js 22.x と 24.x の両方で成功した。
- Vercel の Node.js 24 Preview でビルドと実行が成功した。既知ユーザーの SVG 表示と不在ユーザーの 404 を確認し、初回表示の歪みは Node.js 22 本番より悪化していなかった。

## 24 → 26 の検証記録

- macOS の新規作業ディレクトリで Node.js 26.13.1 と pnpm 12.29.0 を使い、frozen lockfile インストール、本番ビルド、フォーマットと lint のチェック、単体テスト6件が成功した。
- GitHub Actions の frontend ジョブは Node.js 24.x と 26.x の両方で成功した。[CI 実行結果](https://github.com/KATO-Hiro/AtCoderTrophies/actions/runs/49548491368)
- PR #2677 の Vercel frontend Preview はデプロイに成功した。既知ユーザーで 200 と SVG、不在ユーザーで 404 を確認し、両方の Content-Type と Cache-Control は Node.js 22 本番と一致した。初回表示の歪みは悪化していなかった。[PR #2677](https://github.com/KATO-Hiro/AtCoderTrophies/pull/2677)
- Preview のビルドと Function が実際に Node.js 26 を使用していることは、Vercel のデプロイ情報とログで確認する。
