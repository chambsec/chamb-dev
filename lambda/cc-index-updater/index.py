"""
cc-index-updater — one job: remove a post card from writing/index.html in S3
and invalidate CloudFront /writing/.

Event payload:
  { "slug": "my-post-slug" }

No GitHub dependency. No side effects beyond S3 + CloudFront.
"""
import json
import os
import re
import uuid

import boto3

BUCKET  = os.environ['BUCKET']
CF_DIST = os.environ['CF_DIST']
INDEX_KEY = 'writing/index.html'

s3c = boto3.client('s3', region_name='us-east-1')
cf  = boto3.client('cloudfront', region_name='us-east-1')


def handler(event, context):
    slug = (event.get('slug') or '').strip()
    if not slug:
        print('cc-index-updater: ERROR missing slug in event')
        return {'ok': False, 'error': 'missing slug'}

    print(f'cc-index-updater: start slug={slug}')

    # 1 — read
    try:
        obj = s3c.get_object(Bucket=BUCKET, Key=INDEX_KEY)
        html = obj['Body'].read().decode('utf-8')
        print(f'cc-index-updater: read {len(html)} bytes from S3')
    except Exception as e:
        print(f'cc-index-updater: STOP — S3 read failed: {e}')
        return {'ok': False, 'error': 'S3 read failed'}

    # 2 — remove card
    pattern = (
        r'[ \t]*<a\s[^>]*href="/writing/'
        + re.escape(slug)
        + r'/[^"]*"[^>]*>[\s\S]*?</a>\n?'
    )
    html_new, n = re.subn(pattern, '', html, count=1)
    if n == 0:
        print(f'cc-index-updater: WARN card for slug={slug} not found — index may already be clean')
    else:
        print(f'cc-index-updater: card removed for slug={slug}')

    # 3 — update post count
    count_m = re.search(r'(\d+) posts?', html_new)
    if count_m:
        current = int(count_m.group(1))
        new_count = max(0, current - 1)
        label = f'{new_count} post' + ('s' if new_count != 1 else '')
        html_new = re.sub(r'\d+ posts?', label, html_new, count=1)
        print(f'cc-index-updater: count -> {label}')

    # 4 — write
    try:
        s3c.put_object(
            Bucket=BUCKET,
            Key=INDEX_KEY,
            Body=html_new.encode('utf-8'),
            ContentType='text/html',
            CacheControl='no-cache',
        )
        print('cc-index-updater: wrote updated index to S3')
    except Exception as e:
        print(f'cc-index-updater: STOP — S3 write failed: {e}')
        return {'ok': False, 'error': 'S3 write failed'}

    # 5 — invalidate
    try:
        cf.create_invalidation(
            DistributionId=CF_DIST,
            InvalidationBatch={
                'Paths': {'Quantity': 1, 'Items': ['/writing/']},
                'CallerReference': str(uuid.uuid4()),
            },
        )
        print('cc-index-updater: CloudFront /writing/ invalidated')
    except Exception as e:
        print(f'cc-index-updater: STOP — CloudFront invalidation failed: {e}')
        return {'ok': False, 'error': 'CF invalidation failed'}

    print(f'cc-index-updater: done slug={slug}')
    return {'ok': True, 'slug': slug}
