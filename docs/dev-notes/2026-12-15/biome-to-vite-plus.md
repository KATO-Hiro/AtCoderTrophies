# Biome から Vite+ への移行計画

## 採用方針

フロントエンドの lint と整形を、Vite+ に同梱される Oxlint と Oxfmt に移行する。開発依存は `frontend` の `vite-plus` に一本化し、既存の mise・pnpm 環境でプロジェクトローカルの `vp` を使う。開発サーバーと本番ビルドは引き続き Next.js の `pnpm dev` と `pnpm build` を使う。

**Vitest は導入予定とし、今回の移行後に別 PR で設定、テストスクリプト、CI への組み込みを扱う。** Vite+ のパッケージには Vitest が同梱されるため、依存関係には今回の時点で含まれる。

[Vite+ のプロジェクトローカル CLI](https://viteplus.dev/guide/local-cli)

## 移行手順

1. `frontend` で `pnpm add -D -E vite-plus@<採用バージョン>` を実行し、採用版と lockfile を固定する。`pnpm exec vp toolchain` で同梱ツールを確認し、採用版の Node.js 要件をローカルの 22.19.0、CI の 22.x、Vercel の環境で確認する。依存やスクリプトを書き換える `vp migrate` の代わりに、今回の範囲に合わせて手動で設定する。 [自動移行の変更内容](https://viteplus.dev/guide/migrate-rules)
2. `frontend/vite.config.ts` に `lint` と `fmt` を定義する。Oxfmt に幅 100、スペース 2、JS・JSX のシングルクォート、セミコロン、末尾カンマを設定する。`sortImports` を有効にし、`~/` のグループ分けと副作用 import の順序を確認する。 [Vite+ の整形設定](https://viteplus.dev/guide/fmt) · [Oxfmt の設定](https://oxc.rs/docs/guide/usage/formatter/config-file-reference)
3. 下表を基に Oxlint を設定し、両ツールを `frontend/src` に実行して推奨ルールの検出差を確認する。既存の `biome-ignore` 6 箇所を見直し、対応ルールで診断される箇所には理由付きの抑制を移す。`dangerouslySetInnerHTML` の検出には `react/no-danger` を使う。初回は `typeAware` と `typeCheck` を無効にする。現在の `tsconfig.json` の `baseUrl` は Vite+ の型チェッカーでサポートされていない。 [Oxlint のルール](https://oxc.rs/docs/guide/usage/linter/rules) · [Vite+ の型チェックの制約](https://viteplus.dev/guide/troubleshooting)
4. 下表のとおり pnpm スクリプトを切り替える。フロントエンド CI は `pnpm check` を呼び、既存の `pnpm build` も実行する。 [Vite+ の check](https://viteplus.dev/guide/check)
5. `.vscode/extensions.json` と `.vscode/settings.json` を Oxc 拡張に切り替える。リポジトリルートから開いた際にフロントエンドの設定が適用されることと、保存時に import 整理が二重に走らないことを確認する。`AGENTS.md`、`CLAUDE.md`、`docs/CONTRIBUTING.md` の現行手順も更新する。 [Vite+ の IDE 統合](https://viteplus.dev/guide/ide-integration)

| Biome | Oxlint | 重要度 |
| --- | --- | --- |
| `useImportType` | `typescript/consistent-type-imports` | error |
| `useConst` | `eslint/prefer-const` | error |
| `noUnusedVariables` | `eslint/no-unused-vars` | error |
| `noExplicitAny` | `typescript/no-explicit-any` | warn |

| 既存コマンド | 移行後のスクリプト |
| --- | --- |
| `pnpm lint` | `vp check src` |
| `pnpm lint:fix` | `vp check --fix src` |
| `pnpm format` | `vp fmt --write src` |
| `pnpm check` | `vp check src` |

## 移行時に確認する落とし穴

### Node.js と依存の解決

- ローカル CLI も Vite、Vitest、ネイティブの Oxc ツールを含む。採用版の `engines` と同梱ツールの要件を調べ、`node --version` と `pnpm --version` を確認する。`pnpm exec vp toolchain` はバージョン確認に使い、ネイティブツールのロードは `vp fmt` と `vp lint` を実行して確かめる。macOS で通っても、Linux の CI と Vercel で frozen install とビルドまで通す。インストール時に依存のビルドスクリプトや optional dependency に関する診断が出た場合は、対象パッケージと失敗したコマンドを確認してから対処する。 [ローカル CLI](https://viteplus.dev/guide/local-cli) · [Vite+ のリリース](https://github.com/voidzero-dev/vite-plus/releases)
- 公式の手動導入手順には `vite` を Vite+ core に向ける override と、`vitest` を同梱版にそろえる override がある。これはプラグインや依存が直接 import するランタイムを同じ実体にそろえるための設定。現在の `frontend/package.json` に Vite・Vitest の直接依存はない。今回の lint・整形だけの構成では override なしで試し、`pnpm why vite`、`pnpm why vitest`、peer dependency の診断、lockfile の差分を確認する。Vitest を実行する別 PR で公式手順に沿って両 override の要否とバージョンを確定する。 [公式の override とその理由](https://viteplus.dev/guide/local-cli#manual-installation)

### コマンドが通っても検査が抜ける場合

- 現在の追跡対象は `frontend/src` の TS 27、TSX 107、CSS 1 ファイル。切り替え前に `pnpm lint` と `pnpm check` の診断と終了コードを控え、切り替え後は `frontend` から `pnpm exec vp fmt --check src`、`pnpm exec vp lint src`、`pnpm check` をそれぞれ実行する。Oxfmt の Git 除外や対応拡張子の差を確認し、CSS を含め意図したファイルが検査されることを確かめる。`next-env.d.ts`、`.next`、lockfile は現行スクリプトの `src` 指定の範囲外。 [Oxfmt の除外規則](https://oxc.rs/docs/guide/usage/formatter/ignore-files) · [Oxlint の除外規則](https://oxc.rs/docs/guide/usage/linter/ignore-files)
- 採用版で `vp check` はフラグをパスより先に置く。通常は整形違反で止まるので、移行時に lint の差分を調べるときは `vp lint src` も個別に実行する。作業用コピーの TSX に整形違反、未使用変数、`any` を一つずつ入れ、整形違反と lint error で CI が失敗し、warning 単独では成功することを旧コマンドと比較する。CLI と VS Code の両方で同じ設定が効くことを確認してから試験用の変更を取り除く。 [Vite+ の引数順と終了条件](https://viteplus.dev/guide/check) · [Biome CLI の warning オプション](https://biomejs.dev/reference/cli/) · [Oxlint CLI の warning オプション](https://oxc.rs/docs/guide/usage/linter/cli)
- Biome と Oxlint の推奨ルールには差があり、プラグインの有効化でも検出範囲が変わる。既存の診断だけを見ると失われたルールを検出できないため、エラーとして維持する明示ルールに加えて、`dangerouslySetInnerHTML` は未抑制なら検出されることを確認する。JSX 内の抑制は実際の診断位置で効くことを試し、不要な抑制は Oxlint の unused directive 検査で確認する。既存ルールに相当する検出を引き継げない場合は、移行 PR に差分を記録する。 [Oxlint のプラグインと設定](https://oxc.rs/docs/guide/usage/linter/config-file-reference) · [抑制コメント](https://oxc.rs/docs/guide/usage/linter/ignore-comments)

### import の並びとエディター

- Oxfmt の `sortImports` は独自のグループ規則を持つ。初回差分では `~/`、型 import、CSS と副作用 import を確認し、`sortSideEffects` は無効のままとする。上流の `oxfmt --migrate=biome` は整形設定の変換に使える。採用版で利用できる場合は作業用コピーで変換し、結果を `vite.config.ts` の `fmt` と突き合わせる。最終的な整形の差は実ファイルで確認する。 [Oxfmt の移行オプション](https://oxc.rs/docs/guide/usage/formatter/cli) · [ソート規則](https://oxc.rs/docs/guide/usage/formatter/config-file-reference)
- VS Code はリポジトリルート、CLI は `frontend` が作業ディレクトリになる。`frontend/src` の代表的な TSX をルートから開いて保存し、その直後に `pnpm exec vp fmt --check src` を実行する。差が出る場合は拡張が発見した設定、言語別の formatter、既存の `source.organizeImports` を確認する。ルートの JSON/JSONC まで Oxfmt の既定設定で書き換わらないよう、既存の言語別指定も見直す。 [Vite+ の IDE 統合](https://viteplus.dev/guide/ide-integration) · [設定探索の仕様](https://viteplus.dev/guide/troubleshooting)

## 完了条件

- 初回の整形・修正差分をレビューし、再整形で追加差分が出ないことを確認する。
- 検出差を確認してから `@biomejs/biome` と `frontend/biome.json` を削除し、lockfile を更新する。移行前に作業ツリー上の `biome.json` と `next-env.d.ts` の既存変更を確認する。
- クリーンな環境で `pnpm install --frozen-lockfile`、`pnpm check`、`pnpm build` が成功し、GitHub Actions と Vercel のプレビューでも通ることを確認する。

## 採用を見直す条件

Vite+ は Oxlint・Oxfmt に加え Vitest・Rolldown なども同梱する。採用版の Node.js 要件やネイティブ依存が既存の CI・Vercel でのインストールを妨げる場合は、Oxlint と Oxfmt の直接導入を代替案とする。 [Vite+ の同梱ツール](https://viteplus.dev/guide/local-cli)

## 検証結果

- Vite+ 1.10.0、Oxlint 1.97.0、Oxfmt 0.82.0 を Node.js 22.19.0 と pnpm 12.29.0 で実行した。frozen install、`pnpm check`、Next.js の production build が成功した。
- Biome と Oxfmt はともに 135 ファイルを検査した。Oxlint は CSS を除く 134 ファイルを検査した。初回に出た `react/purity` と `react/refs` の警告は `2a20e54` で解消し、修正後の `pnpm check` はエラー・警告ともに 0 件で、`pnpm build` も成功した。
- 一時ファイルで整形違反、未使用変数、未抑制の `dangerouslySetInnerHTML` が終了コード 1、明示的な `any` の警告だけなら終了コード 0 になることを確認した。
- GitHub Actions と Vercel プレビューの成功をユーザーが確認した。
- VS Code でリポジトリルートを開き、TSX を保存した直後に CLI の整形チェックが通ることは未確認。
