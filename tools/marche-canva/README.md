# 出店カレンダー → Canva 自動生成

Googleカレンダー「マルシェ出店予定」を読み、月曜始まり・6週分の日付、赤丸、短い地名を透明PNGに描画し、Canvaの既存デザインへAutofillで差し込むツールです。Webサイトの配信コードとは独立しています。

## 今回の確認結果（2026-10-28）

- 接続済みGoogleカレンダーから2026年11月の5件を読み取り、透明PNGの生成とCanvaの編集下書きでの配置を検証済み。
- **Canvaの表セルはAutofillラベルを設定できない**（APIのunsupported entity type応答で確認）。年月はテキスト、カレンダーは透明画像として差し込む方式を採用。
- 下書きでは元の罫線・背景・星・見出しを維持。表セルの文字と旧赤丸・地名を除去し、同じ位置に透明画像を配置。
- テンプレートを保存済み。datasetの3フィールド確認→Autofillで11月分の新規デザインを作成→ブラウザで完成画像確認まで成功。
- Codexでの実行手順は [CONNECTED_RUN.md](CONNECTED_RUN.md) を参照。独自OAuth登録は不要。
- 下記の独自OAuth認証は、Codexを介さずPython単体で動かす場合の代替手段。接続済みの認証情報はPythonへ転用していません。

## 選べる方法

| 方法 | 特徴 |
| --- | --- |
| 既存デザイン + Autofill（今回） | 今の見た目を保ち、年月と画像の3フィールドで月ごとに新規作成。日付・地名は画像内なのでCanvaで個別編集不可 |
| 全マスを独立テキストへ作り替える | 日付・地名をCanvaで編集可能。42マス分のフィールドと赤丸の出し分けが必要 |
| CSV + 一括作成 | 独自API認証を省ける。CSVの取り込み・生成操作は手動で、完全自動ではない |
| Canvaの編集APIを都度使う | 表の文字や赤丸の座標を変えられるが、接続ツールでは毎回プレビューと保存承認が必要 |

通常デザインを差し込み元として使えるため、Brand Templateの公開は必須ではありません。Autofillが使える有料プランと、独自連携の作成・公開条件はアカウントのDeveloper Portalで確認します。

## ローカル生成

Python 3.10以上とPillowが必要です。既存環境ではPython 3.12 / Pillow 12.2で検証。

```powershell
python -m pip install -r tools/marche-canva/requirements.txt
python tools/marche-canva/pipeline.py --month 2026-11 --events tools/marche-canva/events.local.json
python -m unittest discover -s tools/marche-canva -p 'test_*.py'
```

`events.local.json` は今回取得した実データで、Git対象外です。別の環境ではGoogle REST形式の `{"items": [...]}`、接続ツール形式の `{"events": [...]}` または予定配列を渡せます。繰り返し予定は展開済みの実体を渡してください。ライブ取得はsingleEvents=trueとページングを処理します。

出力は `output/YYYY-MM-overlay.png`（差し込み用）、`YYYY-MM-preview.png`（罫線付き確認用）、`YYYY-MM-model.json`、`YYYY-MM-autofill.json`。すべてGit対象外です。確認用PNGも透明背景です。

Windows標準のTimesと、このPCのNoto Sans JPを使用。別環境では同名のフォントファイルを用意し、`CALENDAR_FONT_DIR`を指定してください。

予定の説明欄に `CanvaLabel: 土浦` と書くとその短い名前を優先します。未指定なら `aliases.json` の会場対応表、所在地の市区町村、会場名の順。8文字超や同日3種類以上のラベルは、内容を落とさずエラーにします。

## Canvaテンプレートの差し込み仕様

| フィールド | 型 | 内容 |
| --- | --- | --- |
| MONTH | text | NOVなど英語3文字 |
| YEAR | text | 2026など |
| CALENDAR_GRID | image | 透明PNG。753.737 × 912.484、左163.131 / 上366.440に配置 |

テンプレートの背景・罫線は固定し、カレンダー画像はトリミングせず全体を表示します。APIは現在のdatasetがこの3フィールドと一致するか検査してからアップロードします。別フィールドの追加・改名時はコード側も見直してください。

## Python単体で実行する場合の初回認証

本人がDeveloper Portalでアプリを登録し、クライアントIDとシークレットを環境変数へ設定します。**チャットやGitへ貼り付けないでください。**

1. Canva: REST API対応アプリを登録。スコープは `design:content:read design:content:write asset:write`。redirect URLは `http://127.0.0.1:8765/callback`。
2. Google Cloud: Calendar APIを有効化し、OAuthクライアントを登録。イベント読取専用スコープを利用。redirect URLは同じ。外部アプリをテスト状態で運用する場合は、Googleのrefresh token有効期間に注意。
3. `CANVA_CLIENT_ID`、`CANVA_CLIENT_SECRET`、`GOOGLE_CLIENT_ID`、`GOOGLE_CLIENT_SECRET`をプロセス環境または実行ユーザーの秘密管理機構で設定。
4. 下記を1つずつ実行し、表示された認可URLを本人が開いて権限を確認する。

```powershell
python tools/marche-canva/oauth.py canva
python tools/marche-canva/oauth.py google
```

トークンは `canva-tokens.local.json` / `google-tokens.local.json` に保存（Git対象外）。認証コードのログを出さず、PKCE・state検証・ループバック待受を使用。`CANVA_TOKEN_FILE` / `GOOGLE_TOKEN_FILE`でユーザー専用の別保存先も指定可能。複数実行によるrefresh tokenの競合を避け、スケジューラーは同時実行しない設定にします。

保存承認後のテンプレートIDを `CANVA_TEMPLATE_DESIGN_ID` に設定すると、ライブ取得から新規デザイン作成まで次の1コマンドで実行できます。

```powershell
python tools/marche-canva/pipeline.py --month 2026-11 --generate
```

一時的な動作検証には `CANVA_ACCESS_TOKEN` / `GOOGLE_ACCESS_TOKEN`も利用可能。期限切れを自動更新できないため、無人運転には上記refresh token方式を使います。

元デザインは上書きせず、`create_from_design`で新規作成します。同じ内容の二重実行はreceiptファイルで停止。APIのPOSTは自動再送しません。受領済みのアップロード・AutofillジョブIDを段階ごとに保存し、タイムアウト後は同じ入力に `--generate --resume` を付けて既存ジョブの確認から再開できます。完了済みなら保存された結果を返し、新しいデザインを作りません。

POST送信前に記録した後、Canvaからの応答を記録する前に停止した場合は結果不明として再送を拒否します。Canva側の作成状況の確認が必要です。プロセスの強制終了で`.lock`ファイルが残った場合も自動削除せず、該当プロセスが終了していることとCanva側の状況を確認してから手動解除します。

PNG/PDFへの書き出しとSNS投稿は未実装で、生成結果はCanvaの編集可能デザインです。

## 定期実行

`run-next-month.ps1` はJST基準で翌月を選び、ライブカレンダーを取得します。`-Generate`を付けるとCanvaにも新規デザインを作成します。

```powershell
powershell.exe -NoProfile -File .\tools\marche-canva\run-next-month.ps1 -Generate
```

初回認証と本番テンプレートでの1回の成功を確認後、Windowsタスクスケジューラーで希望日時に実行します。実行ユーザーは認証したユーザーと同じにし、Pythonの絶対パスを`-Python`で指定、同時実行は拒否する設定にしてください。このリポジトリからタスクの登録・クラウド配備はまだ実行していません。

## 公式仕様

- [Canva Autofill guide](https://www.canva.dev/docs/apps/rest-apis/autofill-guide/)
- [Create design autofill job](https://www.canva.dev/docs/apps/rest-apis/reference/autofills/create-design-autofill-job/)
- [Canva OAuth / PKCE](https://www.canva.dev/docs/apps/rest-apis/authentication/)
- [Google Calendar events.list](https://developers.google.com/workspace/calendar/api/v3/reference/events/list)

共有カレンダーは GOOGLE_CALENDAR_ID または --calendar-id で指定してください。ライブ取得には明示指定が必要です。メインを選ぶ場合は primary を指定します。IDやトークンの実値はコミットしないでください。
