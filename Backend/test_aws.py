import os
import boto3
from dotenv import load_dotenv

# 1. Load the keys from the .env file
load_dotenv()

# 2. Setup the AWS connection
s3 = boto3.client(
    's3',
    aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
    aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY'),
    region_name=os.getenv('AWS_REGION')
)

bucket_name = os.getenv('S3_BUCKET_NAME')

try:
    print(f"Connecting to bucket: {bucket_name}...")
    
    s3.put_object(Bucket=bucket_name, Key='hello_aws.txt', Body='Hello from Delhi!')
    
    print("✅ SUCCESS! File 'hello_aws.txt' was uploaded to your S3 bucket.")
    print("Go check your bucket in the AWS Console!")

except Exception as e:
    print("❌ ERROR: Could not connect.")
    print(e)