"""显式 Milvus 连通性检查，不创建业务 Collection，不打印连接凭证。"""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from shared.infrastructure.config.settings import get_settings
from shared.infrastructure.vectorstore import MilvusConnection, VectorStoreError


def check(settings):
    connection = MilvusConnection(settings)
    try:
        # 两次打开同一路径，验证 SDK 关闭与 Lite 服务锁释放。
        for _ in range(2):
            connection.get_client().list_collections()
            connection.close()
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--temporary", action="store_true", help="独立临时 Lite 路径，检查后删除")
    args = parser.parse_args()
    try:
        settings = get_settings()
        if args.temporary:
            with TemporaryDirectory(prefix="mbz-vector-smoke-") as directory:
                check(
                    settings.model_copy(
                        update={
                            "milvus_uri": str(Path(directory) / "vector.db"),
                            "milvus_token": type(settings.milvus_token)(""),
                        }
                    )
                )
        else:
            check(settings)
    except (VectorStoreError, ValueError, OSError):
        print("Milvus 连接/资源释放失败；请检查可选依赖、运行环境和配置（未输出连接信息）。")
        return 1
    print("Milvus 连接、关闭、重新打开通过。" + ("临时路径清理通过。" if args.temporary else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
