# Material UI v7.3.9 → v9.6.0 移行計画

Material UI は MUI X とメジャーバージョンを揃えるため v8 をスキップした。v7.3.9 で廃止 API を先に置き換え、次の PR で `@mui/material` と `@mui/icons-material` を同時に 9.6.0 に更新する。v9.0.0 の移行ガイドを破壊的変更の確認に使う。 [MUI の公式発表](https://next.mui.com/blog/introducing-mui-v9/) · [v9 移行ガイド](https://mui.com/material-ui/migration/upgrade-to-v9/) · [v9.6.0 リリースノート](https://github.com/mui/material-ui/releases/tag/v9.6.0)

## CI ログで確認した失敗原因

| PR | 失敗した工程 | 原因 |
| --- | --- | --- |
| [#2678](https://github.com/KATO-Hiro/AtCoderTrophies/pull/2678) | Turbopack のバンドル | `@mui/icons-material@9.6.0` が `@mui/material/SvgIcon` の `createSvgIcon` を参照する。組み合わされた `@mui/material@7.3.9` の同パスにはその export がなく、ブラウザー用と SSR 用の両方で失敗する。 |
| [#2679](https://github.com/KATO-Hiro/AtCoderTrophies/pull/2679) | TypeScript の型チェック | `UserSettings.tsx` の `TextField` 7 箇所で TS2322 が発生する。v9 では使用中の `InputProps`、`inputProps`、`InputLabelProps` が削除された。 |

## 1. v7.3.9 で移行準備

- [x] [UserSettings.tsx](../../../../frontend/src/parts/UserSettings/UserSettings.tsx) の `TextField` を移行する。ユーザー ID のアイコンは `slotProps.input.startAdornment`、タイトル欄の `pattern` と行・列・余白の `min` / `max` は `slotProps.htmlInput`、数値欄のラベルの `shrink` は `slotProps.inputLabel` に移す。ランク選択の空の `inputProps` は削除する。 [TextField の移行ガイド](https://mui.com/material-ui/migration/upgrade-to-v9/#textfield-props)
- [x] `@mui/lab` にソースからの参照がないことを確認し、依存宣言とロックファイルから削除する。現在の Lab は Material UI v7 を peer dependency に指定している。TextField の移行と Lab の削除は別々にコミットする。 [現行ロックファイル](../../../../frontend/pnpm-lock.yaml)
- [x] v7.3.9 で固定ロックファイルのインストール、本番ビルド、フォーマット・lint、ユニットテスト6件が通過。生成 HTML で `pattern` と `min` / `max` を確認し、ブラウザーでの動作確認はユーザーが実施した。

## 2. 2 パッケージを同時に v9.6.0 へ更新

- [x] `@mui/material` と `@mui/icons-material` を同じ PR で 9.6.0 に更新する。`frontend/package.json` と `frontend/pnpm-lock.yaml` を一緒にコミットし、アイコンの peer dependency が Material UI 9.6.0 に解決されることを確認する。
- [x] v9.6.0 で固定ロックファイルのインストール、Turbopack の本番ビルドと TypeScript チェック、フォーマット・lint、ユニットテスト6件が通過。CI では Node 26 と指定の pnpm を使い、`frontend/` で以下を実行する。 [フロントエンド CI](../../../../.github/workflows/frontend.yml)

  ```bash
  pnpm install --frozen-lockfile
  pnpm build
  pnpm check
  pnpm test
  ```

## 3. プレビューで回帰確認

- [x] トロフィー生成、タイトルの入力検証、行・列・余白の上下限、テーマ・ランク選択、コピー操作を確認する。v9 では選択欄のラベルの DOM が変わるため、ラベル表示とアクセシブルネームも確認する。 [TextField の変更](https://mui.com/material-ui/migration/upgrade-to-v9/#textfield)
- [x] デスクトップの Links メニューを矢印キー、Home / End、Enter、Esc で操作し、フォーカスとリンク遷移を確認する。モバイルでは Drawer の開閉とリンク遷移を確認する。 [Menu の変更](https://mui.com/material-ui/migration/upgrade-to-v9/#menu-and-menulist)
- [x] 初期表示で Emotion のスタイルが適用され、hydration の警告が出ないことを確認する。v9 の既定ブラウザー対象は Chrome 117、Edge 121、Firefox 121、Safari / iOS Safari 17.0 以降のため、それ以前のバージョンがサポート対象に含まれるかを確認する。 [ブラウザー要件](https://mui.com/material-ui/migration/upgrade-to-v9/#supported-browsers-and-versions)

## 検証状況

ユーザー提供の CI ログと現行コードで、単独更新時の失敗原因を確認済み。Grid は `size` API を使用済みで、使用中のアイコンは v9 の削除一覧に該当しない。ユーザーが v9.6.0 のプレビューでの回帰確認と、PR の CI・プレビュー確認および単独更新 PR #2678・#2679 の整理を含む残項目をすべて確認済みと報告した。移行計画上の残タスクはなし。
