"""Level 4b: write one text file per show and upload them to S3 for a Bedrock Knowledge Base.

Run:  python -m level4_open_book.upload_docs <your-bucket-name>
The bucket must already exist in your account.
"""
import sys

import boto3

from bingebot import catalogue, config


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: python -m level4_open_book.upload_docs <bucket>")
    bucket = sys.argv[1]
    s3 = boto3.client("s3", region_name=config.REGION)
    for show in catalogue.SHOWS:
        key = "catalogue/" + show["title"].lower().replace(" ", "-").replace(":", "").replace("'", "") + ".txt"
        s3.put_object(Bucket=bucket, Key=key, Body=catalogue.document(show).encode("utf-8"))
    print(f"Uploaded {len(catalogue.SHOWS)} documents to s3://{bucket}/catalogue/")


if __name__ == "__main__":
    main()
