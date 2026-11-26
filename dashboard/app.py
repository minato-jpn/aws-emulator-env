import streamlit as st
import base64
import os
from pathlib import Path
import requests
import boto3
import pandas as pd
from boto3.dynamodb.types import TypeDeserializer
from botocore.config import Config

# 接続先や認証情報は環境変数(docker-compose.yaml / emulator-env.sh)から読み込む
ENDPOINT = os.environ.get("AWS_ENDPOINT_URL")
REGION = os.environ.get("AWS_REGION", "us-east-1")
CA_BUNDLE = os.environ.get("AWS_CA_BUNDLE")

MAX_OBJECTS = 1000  # バケットごとに取得するオブジェクトの上限
MAX_ITEMS = 100  # テーブルから取得する項目の上限
CACHE_TTL = 10  # 秒

# AWS Architecture Icons(icon-package)から取り出した SVG
ICON_DIR = Path(__file__).parent / "icons"

st.set_page_config(page_title="AWS Emulator", layout="wide")


@st.cache_resource
def get_client(service):
    config = Config(connect_timeout=3, read_timeout=10, retries={"max_attempts": 2})
    return boto3.client(service, region_name=REGION, config=config)


def check_connection():
    """エンドポイントから HTTP の応答があるかを確認する(ステータスコードは問わない)"""
    try:
        requests.get(ENDPOINT, timeout=3, verify=CA_BUNDLE or True)
    except (requests.RequestException, OSError) as e:
        return str(e)
    return None


def paginate(service, operation, key, **kwargs):
    paginator = get_client(service).get_paginator(operation)
    return [item for page in paginator.paginate(**kwargs) for item in page.get(key, [])]


# ---------- データ取得 ----------


@st.cache_data(ttl=CACHE_TTL)
def list_buckets():
    return paginate("s3", "list_buckets", "Buckets")


@st.cache_data(ttl=CACHE_TTL)
def list_objects(bucket):
    """(オブジェクト一覧, 上限で打ち切ったか) を返す"""
    pages = get_client("s3").get_paginator("list_objects_v2").paginate(Bucket=bucket)
    objects = []
    for page in pages:
        objects.extend(page.get("Contents", []))
        if len(objects) > MAX_OBJECTS:
            return objects[:MAX_OBJECTS], True
    return objects, False


@st.cache_data(ttl=CACHE_TTL)
def list_tables():
    return paginate("dynamodb", "list_tables", "TableNames")


@st.cache_data(ttl=CACHE_TTL)
def describe_table(name):
    return get_client("dynamodb").describe_table(TableName=name)["Table"]


def to_cell(value):
    """DynamoDB の値を表に表示できる文字列にする(列内で型が混ざっても崩れないように)"""
    if isinstance(value, dict):
        return "{" + ", ".join(f"{k}: {to_cell(v)}" for k, v in value.items()) + "}"
    if isinstance(value, (list, set)):
        return "[" + ", ".join(to_cell(v) for v in value) + "]"
    if value is None:
        return "null"
    return str(value)


@st.cache_data(ttl=CACHE_TTL)
def scan_table(name):
    """(項目一覧, 続きがあるか) を返す"""
    res = get_client("dynamodb").scan(TableName=name, Limit=MAX_ITEMS)
    deserializer = TypeDeserializer()
    items = [
        {k: to_cell(deserializer.deserialize(v)) for k, v in item.items()}
        for item in res["Items"]
    ]
    return items, "LastEvaluatedKey" in res


@st.cache_data(ttl=CACHE_TTL)
def list_functions():
    return paginate("lambda", "list_functions", "Functions")


def fetch(label, func, *args):
    """1つのサービスが失敗しても、他の表示は続けられるようにする"""
    try:
        return func(*args)
    except Exception as e:
        st.error(f"{label}の取得に失敗しました: {e}")
        return None


def format_size(size):
    for unit in ["B", "KB", "MB", "GB"]:
        if size < 1024:
            return f"{size:,.0f} {unit}" if unit == "B" else f"{size:,.1f} {unit}"
        size /= 1024
    return f"{size:,.1f} TB"


# ---------- アイコン ----------


def icon_path(name):
    return str(ICON_DIR / f"{name}.svg")


def icon_markdown(name):
    """タブ名の中に画像を埋め込むための Markdown を返す"""
    data = base64.b64encode((ICON_DIR / f"{name}.svg").read_bytes()).decode()
    return f"![](data:image/svg+xml;base64,{data})"


def metric_card(column, icon, label, value):
    with column.container(border=True):
        st.image(icon_path(icon), width=48)
        st.metric(label, value)


def service_header(icon, title):
    with st.container(horizontal=True, vertical_alignment="center"):
        st.image(icon_path(icon), width=48)
        st.subheader(title, width="content")


# ---------- 画面 ----------

st.title("AWS Emulator")

if not ENDPOINT:
    # 未設定のまま boto3 を使うと本物の AWS に接続してしまうため、ここで止める
    st.error(
        "AWS_ENDPOINT_URL が設定されていません。"
        "docker compose で起動するか、`source emulator-env.sh` を実行してください。"
    )
    st.stop()

with st.sidebar:
    st.header("接続情報")
    st.text(f"エンドポイント: {ENDPOINT}")
    st.text(f"リージョン: {REGION}")
    if st.button("最新の状態に更新", width="stretch"):
        st.cache_data.clear()

connection_error = check_connection()
if connection_error:
    st.sidebar.error("未接続")
    st.error(f"エミュレータに接続できません: {connection_error}")
    st.stop()
st.sidebar.success("接続中")

buckets = fetch("S3 バケット", list_buckets)
bucket_objects = {}
for b in buckets or []:
    result = fetch(f"バケット {b['Name']} のオブジェクト", list_objects, b["Name"])
    if result is not None:
        bucket_objects[b["Name"]] = result
tables = fetch("DynamoDB テーブル", list_tables)
functions = fetch("Lambda 関数", list_functions)

# 概要
all_objects = [o for objects, _ in bucket_objects.values() for o in objects]
truncated = any(more for _, more in bucket_objects.values())
# 一部のバケットで取得に失敗した場合、合計は不明として扱う
s3_complete = buckets is not None and len(bucket_objects) == len(buckets)
suffix = "+" if truncated else ""

cols = st.columns(5)
metric_card(cols[0], "s3-bucket", "S3 バケット", "-" if buckets is None else len(buckets))
metric_card(
    cols[1],
    "s3-object",
    "S3 オブジェクト",
    f"{len(all_objects):,}{suffix}" if s3_complete else "-",
)
metric_card(
    cols[2],
    "s3",
    "S3 合計サイズ",
    format_size(sum(o["Size"] for o in all_objects)) + suffix if s3_complete else "-",
)
metric_card(
    cols[3],
    "dynamodb-table",
    "DynamoDB テーブル",
    "-" if tables is None else len(tables),
)
metric_card(
    cols[4],
    "lambda-function",
    "Lambda 関数",
    "-" if functions is None else len(functions),
)

tab_s3, tab_dynamo, tab_lambda = st.tabs(
    [
        f"{icon_markdown('s3')} S3",
        f"{icon_markdown('dynamodb')} DynamoDB",
        f"{icon_markdown('lambda')} Lambda",
    ]
)

with tab_s3:
    service_header("s3", "Amazon S3")
    if buckets == []:
        st.info("バケットはまだありません。")
    elif buckets:
        # バケットが複数あるときだけ、比較用のグラフを出す
        if len(bucket_objects) > 1:
            st.subheader("バケットごとのオブジェクト数")
            counts = pd.DataFrame(
                {
                    "バケット": list(bucket_objects),
                    "オブジェクト数": [len(o) for o, _ in bucket_objects.values()],
                }
            )
            st.bar_chart(counts, x="バケット", y="オブジェクト数", horizontal=True)

        name = st.selectbox("バケット", [b["Name"] for b in buckets])
        if name in bucket_objects:
            objects, more = bucket_objects[name]
            if more:
                st.warning(f"先頭の {MAX_OBJECTS:,} 件のみ表示・集計しています。")
            if not objects:
                st.info("このバケットは空です。")
            else:
                keyword = st.text_input("キーで絞り込み", placeholder="例: log/2026/")
                rows = [
                    {
                        "キー": o["Key"],
                        "サイズ": format_size(o["Size"]),
                        "最終更新 (UTC)": o["LastModified"].strftime("%Y-%m-%d %H:%M:%S"),
                    }
                    for o in objects
                    if keyword in o["Key"]
                ]
                st.dataframe(rows, width="stretch", hide_index=True)

with tab_dynamo:
    service_header("dynamodb", "Amazon DynamoDB")
    if tables == []:
        st.info("テーブルはまだありません。")
    elif tables:
        name = st.selectbox("テーブル", tables)
        table = fetch(f"テーブル {name} の情報", describe_table, name)
        if table:
            keys = ", ".join(
                f"{k['AttributeName']} ({k['KeyType']})" for k in table["KeySchema"]
            )
            st.write(f"**状態:** {table['TableStatus']}　**キー:** {keys}")
        result = fetch(f"テーブル {name} の項目", scan_table, name)
        if result is not None:
            items, more = result
            if more:
                st.warning(f"一部の項目のみ表示しています(最大 {MAX_ITEMS} 件)。")
            if items:
                st.dataframe(pd.DataFrame(items), width="stretch", hide_index=True)
            else:
                st.info("このテーブルに項目はありません。")

with tab_lambda:
    service_header("lambda", "AWS Lambda")
    if functions == []:
        st.info("関数はまだありません。")
    elif functions:
        rows = [
            {
                "関数名": f["FunctionName"],
                "ランタイム": f.get("Runtime", "-"),
                "ハンドラ": f.get("Handler", "-"),
                "メモリ (MB)": f.get("MemorySize"),
                "タイムアウト (秒)": f.get("Timeout"),
                "コードサイズ": format_size(f.get("CodeSize", 0)),
                "最終更新": f.get("LastModified", "-"),
            }
            for f in functions
        ]
        st.dataframe(rows, width="stretch", hide_index=True)
