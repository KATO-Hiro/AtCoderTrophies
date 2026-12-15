# pnpm v9 → v12 の移行記録

## 残りの確認

- [ ] PR3 の Vercel Preview でビルド全体の成功を確認する。pnpm 12.29.0 の選択とインストールの完了は Vercel のログで確認済み。
- [ ] 次回の Dependabot の npm 更新で、複数の YAML ドキュメントを含む lockfile のアプリ依存が依存グラフに反映されるか、更新 PR が `packageManager` の版で lockfile を更新するかを確認する。先頭のドキュメントだけを読むと、アプリ依存のアラートが漏れる可能性がある。[dependabot-core#14794](https://github.com/dependabot/dependabot-core/issues/14794)

## 判断と理由

- **メジャーごとに移行する。** CI と Vercel Preview を各段階で確認し、問題が出た版を切り分けられるようにした。今回の範囲はパッケージマネージャーの更新までとし、アプリ依存の更新、pnpm の新機能の導入、Renovate 移行は別件とした。
- **依存の公開から1日待つ。** pnpm 11 の `minimumReleaseAge` の既定値（1440分）を維持し、Dependabot の npm 更新にも1日の `cooldown` を設定した。公開直後の版を提案することで CI のインストールが失敗するのを避けるため。[pnpm 11 リリースノート](https://github.com/pnpm/pnpm/releases/tag/v11.0.0)
- **Vercel の Git 連携と既定のインストールを使う。** pnpm 11.29.1 は Vercel の Node.js 22.x で、Corepack を有効にせずインストールできた。pnpm 12 は Vercel でのインストール失敗報告があるため、同じ構成で Preview を確認する。報告の一部は `nodeLinker: hoisted` を使う構成で、本プロジェクトは `isolated` を使っている。[Vercel の報告 #17434](https://github.com/vercel/vercel/issues/17434)
- **pnpm 11 への設定移行は不要と判断した。** 移す対象の pnpm 設定がなく、調査時点でインストールスクリプトを持つ依存や Git・tarball 由来の依存もなかったため。今後ビルドスクリプトを持つ依存を追加する場合は `allowBuilds` が必要か確認する。[pnpm 11 への移行ガイド](https://pnpm.io/migration)

## 検証記録

| 段階 | 結果 |
| --- | --- |
| PR0 · #2668 | マージ済み。CI の Node.js と pnpm の指定を修正し、ローカルの build と check が成功。CI と Preview のログ確認は記録なし。 |
| PR1 · #2670 | pnpm 10.34.10。マージ済み。ローカルの install・build・check と、CI・Preview が成功。lockfile の差分なし。 |
| PR2 · #2671 | pnpm 11.29.1。マージ済み。ローカルの install（凍結モードを含む）・build・check と、CI・Preview が成功。lockfile の差分なし。 |
| PR3 | pnpm 12.29.0。mise でインストール・選択できることを確認。Node.js 22.19.0 で install（凍結モードを含む）・build・check が成功。ビルドスクリプトの警告なし。lockfile の先頭に `packageManagerDependencies` の文書が加わり、既存のアプリ依存の文書はバイト単位で一致。CI は通過済み。Vercel のログは `Done in 35ms using pnpm v12.29.0`。 |

## Preview で失敗した場合

1. Preview のログで、選ばれた pnpm の版とインストールのエラーを確認する。版選択が原因なら、Preview で `ENABLE_EXPERIMENTAL_COREPACK=1` を試す。Vercel の同梱 Corepack が pnpm 12 を扱えるかは未確認。[Vercel の Corepack 設定](https://vercel.com/docs/builds/configure-a-build#corepack)
2. Corepack が必要だと確認できた場合は、マージ前に Production 側にも同じ設定を反映する。改善しなければ PR3 を保留し、Preview で動作確認済みの pnpm 11.29.1 を使う。
3. マージ後に問題が発覚した場合は、該当 PR を revert する。移行のために追加した Corepack の環境変数があれば、ロールバック先で必要か確認する。
