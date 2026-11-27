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
- Docker と Docker Compose v2 (2.17 以降が目安)
- Bash と `curl`
- Web ブラウザ (ダッシュボードを見る場合)
- [AWS CLI v2](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html) (ホストから `aws` コマンドで操作する場合)
- 空いている 9297 番と 8501 番のポート
- 初回のビルドと更新時のインターネット接続

AWS アカウントと本物のアクセスキーは不要です。ダッシュボードはコンテナ内で動くため、ホストに Python や Streamlit を入れる必要もありません。

## セットアップ

手順 1〜3 は、このリポジトリの直下で実行します。

### 1. ユーザー ID を確認する

```bash
id -u
id -g
```

どちらも `1000` なら、そのまま次に進みます。違う場合は、`docker-compose.yaml` の `user: "1000:1000"` (2か所) を自分の値に変更してください。

### 2. `aws-emu` コマンドを登録する

`aws-emu` は、このリポジトリの環境をどのディレクトリからでも操作できるコマンドです。

```bash
mkdir -p ~/.local/bin
ln -s "$PWD/bin/aws-emu" ~/.local/bin/aws-emu
type aws-emu
```

`~/.local/bin/aws-emu` のパスが表示されれば、登録できています。

- 見つからない場合は、`~/.local/bin` が `PATH` に含まれているか確認してください。
- `aliased` と表示される場合は、同じ名前のエイリアスが優先されています。`~/.bashrc` などから `alias aws-emu=...` の行を削除して、新しいターミナルを開いてください。
- リポジトリを移動した場合は、リンクを作り直してください。

### 3. 起動する

```bash
aws-emu up -d --build
```

初回は、ベースイメージ、エミュレータ、Python のライブラリをダウンロードします。認証情報の保存先 (`~/.aws/emulator`) は自動で作成します。

### 4. 接続を確認する

```bash
aws-emu aws sts get-caller-identity
```

起動には数秒かかります。失敗した場合は、少し待ってから再実行してください。

> [!WARNING]
> `Account` が `000000000000` であることを確認してください。違う値の場合は本物の AWS に接続しています。それ以上コマンドを実行せず、設定を見直してください。

AWS CLI がない場合は、次のコマンドで `ok` が返ることを確認します。

```bash
curl --cacert ~/.aws/emulator/9297/ca.pem https://127.0.0.1:9297/__admin/health
```

ダッシュボードは次のコマンドで開きます (<http://localhost:8501>)。

```bash
aws-emu dashboard
```

## `aws-emu` の使い方

| コマンド | 内容 |
| --- | --- |
| `aws-emu up -d` | 起動する |
| `aws-emu down` | 停止する (データは消えます) |
| `aws-emu container ls` | コンテナの一覧を表示する (停止中も含む) |
| `aws-emu logs -f [サービス]` | ログを表示し続ける (`Ctrl+C` で終了) |
| `aws-emu bash [サービス]` | コンテナに bash で入る |
| `aws-emu sh [サービス]` | コンテナに sh で入る |
| `aws-emu exec <サービス> <コマンド>` | コンテナ内でコマンドを実行する |
| `aws-emu dashboard` | ダッシュボードをブラウザで開く |
| `aws-emu aws <引数...>` | 接続設定を付けて、ホストの AWS CLI を実行する |
| `aws-emu run <コマンド>` | 接続設定を付けて、ホストでコマンドを実行する |
| `eval "$(aws-emu env)"` | 今のシェルに接続設定を読み込む |
| `aws-emu help` | 使い方を表示する |

上記以外 (`ps`、`restart`、`build` など) は、`docker compose` にそのまま渡します。

サービスは `aws-emulator` と `dashboard` の2つです。`bash` と `sh` でサービスを省略すると、`dashboard` に入ります。

```bash
aws-emu bash                  # dashboard に入る
aws-emu sh aws-emulator       # エミュレータのコンテナに入る
aws-emu exec dashboard python --version
```

`dashboard` コンテナは接続設定が済んでいて、boto3 を使えます。AWS CLI は入れていません。

## ホストから操作する

### 接続設定

接続設定は `emulator-env.sh` にまとめています。ふだんは `source` する必要はありません。

```bash
aws-emu aws s3 ls                 # AWS CLI
aws-emu run python3 main.py       # 自分のプログラムなど
```

この2つは、呼び出し元のシェルの環境変数を変更しません。`main.py` は自分のプログラムに置き換えてください。ホストで boto3 などを使う場合は、ホスト側にもインストールが必要です。

`aws` コマンドをそのまま使いたい場合は、今のシェルに読み込みます。

```bash
eval "$(aws-emu env)"
aws sts get-caller-identity
```

読み込むと、今のシェルの AWS 関連の環境変数が書き換わります。本物の AWS を使うときは、新しいターミナルを開いてください。

`emulator-env.sh` は、本物の認証情報の環境変数と、サービス別の接続先 (`AWS_ENDPOINT_URL_S3` など) を解除します。ただし、`--endpoint-url` や boto3 の `endpoint_url=` で直接指定した接続先は、環境変数より優先されます。

JavaScript や Java など、SDK によっては証明書の追加設定が必要です。

### 操作の例

S3 バケットを作成して、ファイルをアップロードします。`README.md` を指定しているので、リポジトリの直下で実行してください。

```bash
aws-emu aws s3 mb s3://demo-bucket
aws-emu aws s3 cp README.md s3://demo-bucket/docs/README.md
aws-emu aws s3 ls s3://demo-bucket --recursive
```

DynamoDB テーブルを作成して、項目を追加します。

```bash
aws-emu aws dynamodb create-table \
  --table-name demo-table \
  --attribute-definitions AttributeName=id,AttributeType=S \
  --key-schema AttributeName=id,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST

aws-emu aws dynamodb wait table-exists --table-name demo-table

aws-emu aws dynamodb put-item \
  --table-name demo-table \
  --item '{"id": {"S": "001"}, "name": {"S": "sample"}}'
```

ダッシュボードの「最新の状態に更新」を押すと、作成したリソースが表示されます。

## ダッシュボード

- S3 のバケット数・オブジェクト数・合計サイズ、DynamoDB のテーブル数、Lambda の関数数
- S3 のオブジェクト一覧とキーでの絞り込み (バケットごとに最大 1,000 件)
- DynamoDB のテーブル情報と項目 (最大 100 件)
- Lambda の関数一覧

`dashboard/app.py` の変更は、再ビルドせずに反映されます。`dashboard/requirement.txt` を変更した場合は、`aws-emu up -d --build` を実行してください。

## 停止と更新

停止する場合:

```bash
aws-emu down
```

> [!IMPORTANT]
> エミュレータのデータはメモリ上にだけ保存されます。停止や再起動をすると、バケットやテーブルはすべて消えます。

認証情報と証明書は、起動のたびに作り直されます。

エミュレータを最新版に更新する場合 (データは消えます):

```bash
aws-emu build --pull --no-cache
aws-emu up -d
```

## うまく動かないとき

まず、状態とログを確認します。

```bash
aws-emu container ls
aws-emu logs
```

| 症状 | 確認すること |
| --- | --- |
| `Permission denied` が出る | `~/.aws/emulator` の所有者と、`docker-compose.yaml` の `user` が自分の ID と合っているか。root 所有の場合は `sudo chown -R "$(id -u):$(id -g)" ~/.aws/emulator` で直せます |
| ポートが使用中で起動できない | 9297 番と 8501 番を、ほかのプロセスが使っていないか |
| 証明書や認証のエラーが出る | エミュレータが起動しているか。`aws-emu aws` か `aws-emu run` を使うか、`eval "$(aws-emu env)"` で接続設定を読み込んでいるか |
| `aws-emu up` などが起動の操作にならない | `type aws-emu` で、同じ名前のエイリアスが優先されていないか |
| `NotImplemented` が返る | 使用中のエミュレータが、その操作に対応していない可能性があります |

## 構成

```text
.
├── docker-compose.yaml     # エミュレータとダッシュボードの定義
├── Dockerfile              # エミュレータのイメージ
├── emulator-env.sh         # ホストから接続するための環境変数
├── bin/
│   └── aws-emu             # 環境を操作するコマンド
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
