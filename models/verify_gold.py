#!/usr/bin/env python3
"""Quick script to verify gold layer predictions."""
import boto3
import os

s3 = boto3.client('s3')
bucket = os.getenv('S3_BUCKET', 'manoa-raspi-weather')

print(f"Listing predictions in s3://{bucket}/gold/\n")
print("=" * 80)

response = s3.list_objects_v2(Bucket=bucket, Prefix="gold/")

if "Contents" in response:
    for obj in response["Contents"]:
        key = obj["Key"]
        size = obj["Size"]
        modified = obj["LastModified"]
        print(f"{modified} - {key:60s} ({size:,} bytes)")
    
    print("=" * 80)
    print(f"Total: {len(response['Contents'])} file(s)")
    
    # Calculate total size
    total_size = sum(obj["Size"] for obj in response["Contents"])
    print(f"Total size: {total_size:,} bytes ({total_size / 1024:.2f} KB)")
else:
    print("No files found in gold layer")

