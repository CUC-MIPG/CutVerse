"""
S3 项目文件清理工具

用于删除 S3 上指定项目 outputs 目录中的文件。
解决"本地删除文件后 S3 同步又恢复"的问题。

用法:
  # 列出指定项目 outputs 目录下的所有文件
  python s3_cleanup.py --project-id <project_id> --list

  # 删除指定项目 outputs 目录下的所有文件
  python s3_cleanup.py --project-id <project_id> --delete-all

  # 删除匹配关键词的文件
  python s3_cleanup.py --project-id <project_id> --delete --match "bilibili_2025"

  # 删除指定文件名
  python s3_cleanup.py --project-id <project_id> --delete --files file1.md file2.md

环境变量:
  AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION, S3_BUCKET_NAME
  （与 AI Run 服务共享同一份 .env 配置）
"""

import argparse
import os
import sys

# 加载 .env 文件（与 AI Run 共享配置）
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import boto3
from botocore.config import Config


def get_s3_client():
    access_key = os.getenv("AWS_ACCESS_KEY_ID")
    secret_key = os.getenv("AWS_SECRET_ACCESS_KEY")
    region = os.getenv("AWS_REGION", "us-west-2")

    if not access_key or not secret_key:
        print("[ERROR] AWS_ACCESS_KEY_ID 和 AWS_SECRET_ACCESS_KEY 环境变量未设置")
        print("  请检查 .env 文件或系统环境变量")
        sys.exit(1)

    config = Config(
        retries={"max_attempts": 3, "mode": "standard"},
        connect_timeout=10,
        read_timeout=30,
    )

    return boto3.client(
        "s3",
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=region,
        config=config,
    )


def get_bucket_name():
    bucket = os.getenv("S3_BUCKET_NAME", "useit.user.demo.storage")
    return bucket.strip("\"'")


def list_files(client, bucket, prefix):
    """列出 S3 指定前缀下的所有文件"""
    files = []
    paginator = client.get_paginator("list_objects_v2")

    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for obj in page.get("Contents", []):
            files.append({
                "key": obj["Key"],
                "size": obj["Size"],
                "last_modified": obj["LastModified"].strftime("%Y-%m-%d %H:%M:%S"),
            })

    return files


def delete_files(client, bucket, keys):
    """批量删除 S3 文件"""
    if not keys:
        print("没有要删除的文件")
        return

    # S3 批量删除，每次最多 1000 个
    for i in range(0, len(keys), 1000):
        batch = keys[i : i + 1000]
        response = client.delete_objects(
            Bucket=bucket,
            Delete={"Objects": [{"Key": k} for k in batch]},
        )
        deleted = response.get("Deleted", [])
        errors = response.get("Errors", [])

        for d in deleted:
            print(f"  [DELETED] {d['Key']}")
        for e in errors:
            print(f"  [ERROR]   {e['Key']}: {e['Message']}")


def main():
    parser = argparse.ArgumentParser(description="S3 项目文件清理工具")
    parser.add_argument("--project-id", required=True, help="项目 ID")
    parser.add_argument("--list", action="store_true", help="列出 outputs 目录中的文件")
    parser.add_argument("--delete-all", action="store_true", help="删除 outputs 目录中的所有文件")
    parser.add_argument("--delete", action="store_true", help="删除匹配的文件")
    parser.add_argument("--match", type=str, help="仅删除文件名包含此关键词的文件")
    parser.add_argument("--files", nargs="+", help="指定要删除的文件名列表")
    parser.add_argument("--prefix", type=str, default="outputs", help="子目录前缀（默认 outputs）")
    parser.add_argument("--yes", "-y", action="store_true", help="跳过确认直接执行")

    args = parser.parse_args()

    client = get_s3_client()
    bucket = get_bucket_name()
    prefix = f"projects/{args.project_id}/{args.prefix}/"

    print(f"Bucket:  {bucket}")
    print(f"Prefix:  {prefix}")
    print()

    # 列出文件
    files = list_files(client, bucket, prefix)

    if not files:
        print("该目录下没有文件")
        return

    if args.list:
        print(f"找到 {len(files)} 个文件:\n")
        for f in files:
            name = f["key"].split("/")[-1]
            print(f"  {name:50s}  {f['size']:>10,} bytes  {f['last_modified']}")
        return

    # 确定要删除的文件
    keys_to_delete = []

    if args.delete_all:
        keys_to_delete = [f["key"] for f in files]
    elif args.delete:
        if args.match:
            keys_to_delete = [f["key"] for f in files if args.match in f["key"]]
        elif args.files:
            target_names = set(args.files)
            keys_to_delete = [
                f["key"] for f in files if f["key"].split("/")[-1] in target_names
            ]
        else:
            print("[ERROR] 使用 --delete 时需要指定 --match 或 --files")
            sys.exit(1)

    if not keys_to_delete:
        print("没有匹配的文件")
        return

    # 显示要删除的文件
    print(f"将要删除 {len(keys_to_delete)} 个文件:\n")
    for key in keys_to_delete:
        print(f"  {key}")
    print()

    # 确认
    if not args.yes:
        confirm = input("确认删除？(y/N): ").strip().lower()
        if confirm != "y":
            print("已取消")
            return

    # 执行删除
    print("\n正在删除...")
    delete_files(client, bucket, keys_to_delete)
    print(f"\n完成！已删除 {len(keys_to_delete)} 个文件")


if __name__ == "__main__":
    main()
