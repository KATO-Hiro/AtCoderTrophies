# Vite+ 経由の Vitest 導入計画

初回は frontend の Node 単体テストと、既存の GitHub Actions での実行を導入する。React コンポーネントテスト、ブラウザテスト、カバレッジ計測は後続の検討対象とする。

## 構成

- `frontend/vite.config.ts` の既存の `defineConfig` に `test` を追加する。初回は `environment: 'node'`、`include: ['src/**/*.test.ts']` とする。テストでは `describe`、`expect`、`test` を `vite-plus/test` から明示的に import する。Vite+ 1.10.0 が Vitest 5.1.2 を同梱しているため、設定ファイルは既存の一つで済み、追加依存も不要。[Vite+ の Test ガイド](https://viteplus.dev/guide/test)、[Vitest の environment 設定](https://vitest.dev/config/environment)
- NoviSteps の `include` で対象を絞る方法と、Node を既定にする方針を参考にする。初回は単一の glob で足りる。将来 DOM が必要になったときは、必要なテストだけ jsdom を指定する構成を検討する。[NoviSteps の vite.config.ts](https://github.com/AtCoder-NoviSteps/AtCoderNoviSteps/blob/staging/vite.config.ts)
- Next.js Pages Router の公式ガイドは、React コンポーネントをテストするときの依存関係と設定の参考にする。初回はスコア整形関数を対象にするため、React Testing Library、jsdom、React 用プラグインは不要。[Next.js Pages Router の Vitest ガイド](https://nextjs.org/docs/pages/guides/testing/vitest)

## 実装時のコミット

1. **Add frontend unit tests with Vite+**
   `frontend/package.json` に `"test": "vp test"` を追加し、既存の Vite+ 設定にテスト設定を加える。`src/utils/abridgeScore.test.ts` を対象の関数と同じディレクトリに置く。`test.each` を使い、入力と期待値の組を個別のテストケースとして実行する。`0.9` → `0pt`、`999` → `999pt`、`1000` → `1.0kpt`、`999900` → `999.9kpt`、`999901` → `1.0Mpt`、`-1000` → `-1.0kpt` を確認する。`AGENTS.md` の frontend コマンドに `pnpm test` を追記する。
2. **Run frontend unit tests in CI**
   `.github/workflows/frontend.yml` の Test TODO を `frontend` で `pnpm test` を実行するステップに置き換える。既存の Node 22.x と frozen lockfile インストールを使い、テスト失敗をジョブの失敗として扱う。

## 完了条件

- `frontend` で mise の Node 22.19.0 と pnpm 12.29.0 を使い、`pnpm test`、`pnpm check`、`pnpm build` が成功する。
- GitHub Actions の既存の frontend ジョブでテストが検出され、成功する。
- 計画時点では `mise exec -- pnpm exec vp test --version` で Vitest 5.1.2 の起動を確認済み。テストファイルがまだないため、このコマンドの終了コードは 1 だった。
