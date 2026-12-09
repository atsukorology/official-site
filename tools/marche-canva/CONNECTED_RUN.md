# 接続済みGoogle Calendar / Canvaを使う実行手順

このチャットの定期実行用。独自OAuthアプリやAPIキーは不要で、接続済みプラグインを使用する。Pythonは透明画像の生成だけを担当し、クラウドへの読み書きはコネクターで行う。

## 対象

- タイムゾーン: Asia/Tokyo。
- 毎月25日9時に、その時点の翌月分を作成する。
- CanvaテンプレートとGoogleカレンダーは接続済み環境から指定。個別のIDや編集リンクはコミットしない。
- フィールド: `MONTH:text`、`YEAR:text`、`CALENDAR_GRID:image`。

## 実行

1. Asia/Tokyoの実行日から翌月の1日0時と翌々月の1日0時を計算。Google Calendarの検索でこの期間を明示し、すべてのページを取得。予定は読取専用で、更新しない。
2. 読み取った予定を `tools/marche-canva/output/YYYY-MM-events.local.json` に `{"events":[...]}` の形で保存。取得が失敗・不完全なら古い予定や架空データで代替しない。
3. `python tools/marche-canva/pipeline.py --month YYYY-MM --events tools/marche-canva/output/YYYY-MM-events.local.json` を実行。必要なら既存Pythonの絶対パスを使う。`--generate` は付けない。
4. 生成した`YYYY-MM-model.json`と`YYYY-MM-overlay.png`、テンプレートIDからSHA-256を計算し、`output/connector-runs.local.json` の同月・同ハッシュの記録を確認。ハッシュの計算式は下記。完了済みなら既存Canvaデザインが残っていることをget-designで確認し、再作成しない。結果不明のpending記録があれば、現在のツール履歴やCanvaの同月デザインを確認し、むやみに再送しない。
5. Canvaのget-design-datasetでフィールド名と型を確認。一致しなければ停止して報告。
6. 外部への書き込み前に、対象月・ハッシュ・`status:pending` を実行記録へ保存する。テンプレートの編集トランザクションは不要。
7. Canvaのcreate-upload-urlを呼び、`YYYY-MM-overlay.png`のバイト列を返されたURLへ一度だけPOST。Content-Typeは`application/octet-stream`。multipart/base64化しない。URLや認証情報は実行記録へ残さず、返ったasset IDのみ記録。ネットワークエラー時は元リクエストが届いたか判断し、使用済みURLを再利用しない。
8. Canvaのautofill-designを呼ぶ。sourceは `design_id:TEMPLATE_DESIGN_ID`、`update_in_place`は指定せず、タイトルは「マルシェ出店予定 YYYY年M月（自動生成）」。`MONTH`にはmodelのmonth_label、`YEAR`にはyear、`CALENDAR_GRID`にはアップロードしたasset_idを渡す。元テンプレートや過去の生成結果を上書きしない。
9. 生成されたdesign IDをget-designで検証し、サムネイルまたはブラウザで画像も確認する。日付の位置と地名が対象月の予定に対応することをmodelと照合。失敗時は新規生成を繰り返さず、job IDがある場合はそのジョブを確認する。
10. 成功したら実行記録を `status:complete` にし、対象月・ハッシュ・asset ID・job ID・design ID・編集URLを保存。新規作成完了、失敗、本人操作が必要な場合を通知する。同じ内容の確認だけで変更がなければ静かに終了する。SNS投稿や外部メッセージ送信は行わない。

```python
digest = hashlib.sha256(
    json.dumps(['TEMPLATE_DESIGN_ID', model], sort_keys=True).encode()
    + overlay_path.read_bytes()
).hexdigest()
```

## 検証済み

2026-10-28、テンプレート保存→datasetの3フィールド確認→Autofillによる新規生成→ブラウザでの目視確認まで成功。


ローカル実行なので、実行時にはPCを起動し、Codexアプリとプラグインの接続を維持する。
