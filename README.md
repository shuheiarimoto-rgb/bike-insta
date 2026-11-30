# bike-insta

@aripota.xl883n の自動投稿用リポジトリ。

## 投稿のしかた

`queue/` の下に投稿ごとのフォルダを作ってpushすると、GitHub Actions が Instagram に投稿し、`posted/` に移します。

```
queue/2026-12-01-nousha/
  1.jpg            画像（JPEG。2枚以上ならカルーセル。ファイル名順）
  caption.txt      キャプション
  publish_at.txt   任意。例: 2026-12-01 20:00（JST）。この時刻以降に投稿
```

## 必要な Secrets

- `IG_TOKEN`：Instagram API（Instagramログイン）の長期トークン
- `GH_PAT`：任意。トークン自動延長の保存用
