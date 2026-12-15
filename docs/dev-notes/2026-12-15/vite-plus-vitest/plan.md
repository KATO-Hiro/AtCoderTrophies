# Vite+ 経由の Vitest 導入メモ

## 導入時の判断

- 既存の Vite+ に同梱される Vitest を使い、テストランナーの依存関係と設定を増やさずに導入した。[Vite+ の Test ガイド](https://viteplus.dev/guide/test)
- 初回は、外部 API や DOM を必要としないスコア整形を対象にした。表示単位の境界を検証しながら、ローカルと既存の frontend CI でテストを実行できる構成を作るのが目的。Node を既定にする方針は NoviSteps を参考にした。[NoviSteps の vite.config.ts](https://github.com/AtCoder-NoviSteps/AtCoderNoviSteps/blob/staging/vite.config.ts)
- React コンポーネントテスト、ブラウザテスト、カバレッジ計測は後続の検討対象とした。DOM が必要になったら、対象ファイルだけで jsdom を使う構成を検討する。[Next.js Pages Router の Vitest ガイド](https://nextjs.org/docs/pages/guides/testing/vitest)

## 検証と残りタスク

- ローカルでは mise の固定バージョンで、単体テスト6件、フォーマットと lint のチェック、Next.js の本番ビルドが成功した。
- GitHub Actions の frontend ジョブでテストが検出され、成功することを確認する。メモ更新時点では、このブランチの frontend ワークフローの実行履歴は取得できなかった。
