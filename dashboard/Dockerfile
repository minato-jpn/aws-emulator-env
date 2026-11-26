FROM python:3.12-slim

WORKDIR /app

# 依存関係を先に入れて、app.py の変更だけなら再インストールされないようにする
COPY requirement.txt .
RUN pip install --no-cache-dir -r requirement.txt

COPY . .

USER 1000
ENV HOME=/tmp

EXPOSE 8501

ENTRYPOINT ["streamlit", "run", "app.py"]
# コンテナ内は 0.0.0.0 で待ち受ける(ホスト側の公開先は compose で 127.0.0.1 に限定)
CMD ["--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--server.runOnSave=true", "--browser.serverAddress=localhost","--browser.gatherUsageStats=false"]
