# AWS Emulator ローカル開発環境

[AWS Emulator](https://github.com/aws/aws-emulator) と、中のリソースを確認できる Streamlit ダッシュボードを、Docker Compose でまとめて起動する環境です。

> このリポジトリは個人が作成したもので、AWS の公式プロジェクトではありません。

| サービス | URL | 内容 |
| --- | --- | --- |
| AWS Emulator | `https://127.0.0.1:9297` | AWS の API をローカルで再現するエミュレータ |
| ダッシュボード | <http://localhost:8501> | S3・DynamoDB・Lambda のリソースを表示 |

## 必要なもの

- Linux (x86_64)
  - `Dockerfile` が x86_64 用のパッケージを指定しています。
- Docker と Docker Compose
- [AWS CLI v2](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html) (ホストからコマンドで操作する場合)

## セットアップ

以下のコマンドは、このリポジトリの直下で実行します。

### 1. ユーザー ID を確認する

```bash
id -u
id -g
```

どちらも `1000` なら、そのまま次に進みます。違う場合は、`docker-compose.yaml` の `user: "1000:1000"` (2か所) を自分の値に変更してください。

### 2. 認証情報の保存先を作る

```bash
mkdir -p ~/.aws/emulator
```

先に作らないと Docker が root 所有で作成し、エミュレータがファイルを書き込めなくなります。

### 3. 起動する

```bash
docker compose up -d --build
```

初回は、ベースイメージ、エミュレータ、Python のライブラリをダウンロードします。

### 4. 起動を確認する

起動には数秒かかります。次のコマンドで `ok` が返れば準備完了です。失敗した場合は、少し待ってから再実行してください。

```bash
curl --cacert ~/.aws/emulator/9297/ca.pem https://127.0.0.1:9297/__admin/health
```

ブラウザで <http://localhost:8501> を開くと、ダッシュボードが表示されます。

## AWS CLI で操作する

環境変数を読み込みます。

```bash
source emulator-env.sh
```

接続先を確認します。

```bash
aws sts get-caller-identity
```

> [!WARNING]
> `Account` が `000000000000` であることを確認してください。違う値の場合は本物の AWS に接続しています。それ以上コマンドを実行せず、環境変数を見直してください。

`emulator-env.sh` は、今のシェルの AWS 関連の環境変数を書き換えます。本物の AWS を使うときは、新しいターミナルを開いてください。

### 操作の例

S3 バケットを作成して、ファイルをアップロードします。

```bash
aws s3 mb s3://demo-bucket
aws s3 cp README.md s3://demo-bucket/docs/README.md
aws s3 ls s3://demo-bucket --recursive
```

DynamoDB テーブルを作成して、項目を追加します。

```bash
aws dynamodb create-table \
  --table-name demo-table \
  --attribute-definitions AttributeName=id,AttributeType=S \
  --key-schema AttributeName=id,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST

aws dynamodb wait table-exists --table-name demo-table

aws dynamodb put-item \
  --table-name demo-table \
  --item '{"id": {"S": "001"}, "name": {"S": "sample"}}'
```

ダッシュボードの「最新の状態に更新」を押すと、作成したリソースが表示されます。

## ダッシュボード

- S3 のバケット数・オブジェクト数・合計サイズ、DynamoDB のテーブル数、Lambda の関数数
- S3 のオブジェクト一覧とキーでの絞り込み (バケットごとに最大 1,000 件)
- DynamoDB のテーブル情報と項目 (最大 100 件)
- Lambda の関数一覧

`dashboard/app.py` の変更は、再ビルドせずに反映されます。`dashboard/requirement.txt` を変更した場合は、`docker compose up -d --build` を実行してください。

## 停止と更新

停止する場合:

```bash
docker compose down
```

> [!IMPORTANT]
> エミュレータのデータはメモリ上にだけ保存されます。停止や再起動をすると、バケットやテーブルはすべて消えます。

認証情報と証明書は、起動のたびに作り直されます。

エミュレータを最新版に更新する場合 (データは消えます):

```bash
docker compose build --pull --no-cache
docker compose up -d
```

## うまく動かないとき

まず、状態とログを確認します。

```bash
docker compose ps -a
docker compose logs
```

| 症状 | 確認すること |
| --- | --- |
| `Permission denied` が出る | `~/.aws/emulator` の所有者と、`docker-compose.yaml` の `user` が自分の ID と合っているか。root 所有の場合は `sudo chown -R "$(id -u):$(id -g)" ~/.aws/emulator` で直せます |
| ポートが使用中で起動できない | 9297 番と 8501 番を、ほかのプロセスが使っていないか |
| 証明書や認証のエラーが出る | エミュレータを起動したあとで、`source emulator-env.sh` を実行したか |
| `NotImplemented` が返る | 使用中のエミュレータが、その操作に対応していない可能性があります |

## 構成

```text
.
├── docker-compose.yaml     # エミュレータとダッシュボードの定義
├── Dockerfile              # エミュレータのイメージ
├── emulator-env.sh         # ホストから接続するための環境変数
└── dashboard/
    ├── Dockerfile          # ダッシュボードのイメージ
    ├── app.py              # Streamlit アプリ
    ├── requirement.txt     # Python の依存ライブラリ
    └── icons/              # 表示に使うアイコン
```

## 注意事項

- ローカルでの開発と学習のための環境です。本番のデータは入れないでください。
- ポートは `127.0.0.1` にだけ公開しています。ダッシュボードには認証がないため、外部に公開しないでください。
- エミュレータは IAM の権限テストには使えません。
- エミュレータが実行する Lambda のコードは隔離されません。信頼できないコードは実行しないでください。
- エミュレータのテレメトリは無効にしています (`--telemetry off`)。ダッシュボードの Streamlit の利用統計も無効です。
- `~/.aws/emulator` の中のファイルは、リポジトリに追加しないでください。

## アイコンについて

`dashboard/icons/` の SVG は、Amazon Web Services の [AWS Architecture Icons](https://aws.amazon.com/architecture/icons/) です。ファイル名だけを変更し、中身は改変していません。

AWS は [aws-icons-for-plantuml](https://github.com/awslabs/aws-icons-for-plantuml) で提供するアイコンに、[CC BY-ND 2.0](https://creativecommons.org/licenses/by-nd/2.0/) を適用しています。このリポジトリのアイコンは、そこからではなく公式のアイコンパッケージから取り出したものです。

アイコンの権利は権利者に帰属し、このリポジトリのコードとは扱いが異なります。再利用する場合は、AWS の利用条件を確認してください。
