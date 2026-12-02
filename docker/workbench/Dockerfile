# P01 workbench: Hadoop 3.3.6 client (HDFS/YARN commands, job submission) + Spark 3.5.5 SQL with Iceberg 1.8.1
# + Python 3 scikit-learn stack. Runs the pipeline orchestration; heavy processing happens on YARN.
ARG HADOOP_IMAGE=apache/hadoop:3.3.6
ARG SPARK_IMAGE=apache/spark:3.5.5-scala2.12-java11-python3-ubuntu
FROM ${HADOOP_IMAGE} AS hadoop

FROM ${SPARK_IMAGE}
USER root
ARG ICEBERG_VERSION=1.8.1
ARG ICEBERG_SHA1=f93a7f45d9414f32aefeb37182b026c1e2bb71bd

COPY --from=hadoop /opt/hadoop /opt/hadoop
RUN rm -rf /opt/hadoop/share/doc /opt/hadoop/share/hadoop/*/sources /opt/hadoop/share/hadoop/*/jdiff \
        /opt/hadoop/share/hadoop/*/webapps /opt/hadoop/share/hadoop/tools

# Iceberg Spark runtime, pinned by SHA-1 (value published by Maven Central for this exact artifact)
RUN python3 - <<EOF
import hashlib, urllib.request
url = "https://repo1.maven.org/maven2/org/apache/iceberg/iceberg-spark-runtime-3.5_2.12/${ICEBERG_VERSION}/iceberg-spark-runtime-3.5_2.12-${ICEBERG_VERSION}.jar"
data = urllib.request.urlopen(url, timeout=600).read()
assert hashlib.sha1(data).hexdigest() == "${ICEBERG_SHA1}", "Iceberg runtime checksum mismatch"
open("/opt/spark/jars/" + url.rsplit("/", 1)[1], "wb").write(data)
print("iceberg runtime ok", len(data))
EOF

COPY requirements.txt /tmp/requirements.txt
RUN (python3 -m pip --version || (apt-get update && apt-get install -y --no-install-recommends python3-pip && rm -rf /var/lib/apt/lists/*)) \
    && python3 -m pip install --no-cache-dir "pip==24.2" && python3 -m pip install --no-cache-dir -r /tmp/requirements.txt

ENV HADOOP_HOME=/opt/hadoop \
    HADOOP_CONF_DIR=/opt/hadoop/etc/hadoop \
    PATH=/opt/hadoop/bin:/opt/spark/bin:${PATH} \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=0
WORKDIR /workspace
