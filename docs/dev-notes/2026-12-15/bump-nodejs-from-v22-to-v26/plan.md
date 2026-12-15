# Node.js 26 移行メモ

## 移行時の判断

- 22 → 24 → 26 の順に CI と Vercel Preview を比較し、TLS・モジュール読み込みの変更と、26 での HTTP クライアントの変更を段階ごとに切り分けた。23 と 25 は EOL。NoviSteps の2段階移行を参考にした。[Node.js のサポート状況](https://nodejs.org/en/about/previous-releases) · [NoviSteps #3125](https://github.com/AtCoder-NoviSteps/AtCoderNoviSteps/pull/3125) · [NoviSteps #4264](https://github.com/AtCoder-NoviSteps/AtCoderNoviSteps/pull/4264)
- 主要依存の対応範囲を確認し、現行のロックファイルで検証した。特に、トロフィー API は外向き通信の例外をユーザー未検出の 404 として返し得るため、Vercel で HTTP/2 を交渉する Node.js 26 では、既知ユーザーの SVG 本文まで確認した。初回表示の歪みは移行前からあるため、悪化の有無を比較した。[Node.js 22 → 24 公式移行ガイド](https://nodejs.org/ja/blog/migrations/v22-to-v24) · [Node.js 26 リリースノート](https://nodejs.org/en/blog/release/v26.0.0) · [Vercel の HTTP/2 説明](https://vercel.com/docs/functions/runtimes/node-js/advanced-node-configuration#http2-for-fetch-on-node-js-26)

## 検証結果

- frontend CI は 22・24、続いて 24・26 の組み合わせで成功した。最終設定を適用したローカルの Node.js 26.13.1 でも、frozen lockfile インストール、本番ビルド、フォーマットと lint のチェック、単体テスト6件が成功した。[24・26 の CI 実行結果](https://github.com/KATO-Hiro/AtCoderTrophies/actions/runs/49548491368)
- Vercel Preview は 24 と 26 でビルドと Function の実行を確認した。既知ユーザーで 200 と SVG、不在ユーザーで 404 を確認し、初回表示の歪みは Node.js 22 本番より悪化しなかった。26 の Preview は Content-Type と Cache-Control も本番と一致した。[PR #2677](https://github.com/KATO-Hiro/AtCoderTrophies/pull/2677)

## 残りタスク

- Node.js 26 専用にした最終コミットで frontend CI が通ることを確認する。
- 本番デプロイ後に、Vercel のビルドと Function が Node.js 26 で動くこと、トロフィー API の 200・404 と初回表示が Preview の結果と一致することを確認する。[Vercel の Node.js バージョン設定](https://vercel.com/docs/functions/runtimes/node-js/node-js-versions)
