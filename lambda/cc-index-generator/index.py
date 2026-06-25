"""
cc-index-generator

One job: read all Published articles from cc-writing-index DynamoDB table,
sort newest-first, regenerate writing/index.html from scratch, write to S3,
commit to GitHub, and invalidate CloudFront /writing/*.

Event payload: {} (no inputs required)
Returns: { "ok": true, "count": N }
"""
import json, boto3, uuid, os, urllib.request, urllib.error, base64
from html import escape
from datetime import datetime, timezone
from boto3.dynamodb.conditions import Attr

BUCKET       = os.environ.get('BUCKET', 'chambsec-resume')
CF_DIST      = os.environ.get('CF_DIST', 'E15STNEPORHNJV')
GITHUB_REPO  = os.environ.get('GITHUB_REPO', 'chambsec/cloud-resume-challenge')
GITHUB_SECRET = os.environ.get('GITHUB_SECRET', 'dbd/dev/github')
INDEX_TABLE  = 'cc-writing-index'

db  = boto3.resource('dynamodb', region_name='us-east-1')
s3c = boto3.client('s3', region_name='us-east-1')
cf  = boto3.client('cloudfront', region_name='us-east-1')
sm  = boto3.client('secretsmanager', region_name='us-east-1')


# ---------------------------------------------------------------------------
# GitHub helpers
# ---------------------------------------------------------------------------

def _github_token():
    secret = sm.get_secret_value(SecretId=GITHUB_SECRET)['SecretString']
    try:
        return json.loads(secret)['token']
    except Exception:
        return secret.strip()


def _github_sha(token, path):
    url = 'https://api.github.com/repos/' + GITHUB_REPO + '/contents/' + path
    req = urllib.request.Request(url, headers={
        'Authorization': 'token ' + token,
        'User-Agent': 'cc-index-generator',
        'Accept': 'application/vnd.github.v3+json',
    })
    try:
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read()).get('sha')
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def _github_put(token, path, content_bytes, message):
    sha = _github_sha(token, path)
    url = 'https://api.github.com/repos/' + GITHUB_REPO + '/contents/' + path
    body = {'message': message, 'content': base64.b64encode(content_bytes).decode('utf-8')}
    if sha:
        body['sha'] = sha
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode('utf-8'),
        headers={
            'Authorization': 'token ' + token,
            'Content-Type': 'application/json',
            'User-Agent': 'cc-index-generator',
            'Accept': 'application/vnd.github.v3+json',
        },
        method='PUT'
    )
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read()).get('commit', {}).get('sha', '')


# ---------------------------------------------------------------------------
# HTML template
# ---------------------------------------------------------------------------

HEADER = r'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="description" content="Writing by Chris Chambers — cloud security, AWS, compliance engineering, and the journey from healthcare IT to cloud infrastructure.">
  <meta property="og:title" content="Writing — Chris Chambers">
  <meta property="og:description" content="Cloud security, AWS, compliance engineering, and the journey from healthcare IT to cloud infrastructure.">
  <meta property="og:url" content="https://chamb.dev/writing">
  <meta name="twitter:card" content="summary">
  <title>Writing — Chris Chambers</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;700&family=Inter:wght@300;400;500&display=swap" rel="stylesheet">
  <style>
    *, *::before, *::after { margin: 0; padding: 0; box-sizing: border-box; }
    html { scroll-behavior: smooth; }
    :root {
      --bg:        #F5F4F0;
      --surface:   #EEECEA;
      --border:    #D4D2CE;
      --text:      #1A1C1B;
      --muted:     #888B89;
      --subtle:    #4A4D4C;
      --dim:       #AAAEAD;
      --accent:    #C8391D;
      --accent-dk: #A82E16;
      --mono:      'JetBrains Mono', monospace;
      --sans:      'Inter', sans-serif;
      --transition: background 0.25s ease, color 0.25s ease, border-color 0.25s ease;
    }
    body.dark {
      --bg:        #252420;
      --surface:   #2E2D29;
      --border:    #3A3935;
      --text:      #E8E6E0;
      --muted:     #6B6B68;
      --subtle:    #A8A6A0;
      --dim:       #555552;
      --accent:    #E04B2A;
      --accent-dk: #C83D20;
    }
    body { background: var(--bg); color: var(--text); font-family: var(--sans); font-size: 15px; line-height: 1.7; -webkit-font-smoothing: antialiased; transition: var(--transition); }
    a { color: inherit; text-decoration: none; }
    .container { max-width: 1100px; margin: 0 auto; padding: 0 3rem; }
    nav { position: sticky; top: 0; z-index: 100; background: var(--bg); border-bottom: 0.5px solid var(--border); transition: var(--transition); }
    .nav-inner { max-width: 1100px; margin: 0 auto; padding: 1.25rem 3rem; display: flex; justify-content: space-between; align-items: center; }
    .nav-left { display: flex; align-items: center; gap: 2.5rem; }
    .nav-logo { font-family: var(--mono); font-size: 14px; font-weight: 700; color: var(--text); }
    .nav-logo span { color: var(--accent); }
    .nav-links { display: flex; gap: 2rem; list-style: none; }
    .nav-links a { font-family: var(--mono); font-size: 12px; color: var(--muted); letter-spacing: 0.04em; transition: color 0.2s; }
    .nav-links a:hover { color: var(--text); }
    .nav-links a.active { color: var(--accent); }
    .theme-toggle { background: none; border: 0.5px solid var(--border); color: var(--muted); cursor: pointer; width: 32px; height: 32px; display: flex; align-items: center; justify-content: center; transition: border-color 0.2s, color 0.2s; }
    .theme-toggle:hover { border-color: var(--accent); color: var(--accent); }
    .icon-sun { display: none; } .icon-moon { display: block; }
    body.dark .icon-sun { display: block; } body.dark .icon-moon { display: none; }
    .page-header { padding: 4rem 0 3rem; border-bottom: 0.5px solid var(--border); }
    .page-title { font-family: var(--mono); font-size: clamp(2rem, 4vw, 3rem); font-weight: 700; line-height: 1.1; letter-spacing: -0.02em; color: var(--text); margin-bottom: 0.75rem; }
    .page-title span { color: var(--accent); }
    .page-desc { font-size: 15px; font-weight: 300; color: var(--muted); max-width: 480px; }
    .filter-bar { display: flex; gap: 6px; padding: 1.5rem 0; border-bottom: 0.5px solid var(--border); flex-wrap: wrap; }
    .filter-btn { font-family: var(--mono); font-size: 10px; letter-spacing: 0.08em; text-transform: uppercase; padding: 4px 12px; border: 0.5px solid var(--border); color: var(--muted); background: none; cursor: pointer; transition: all 0.15s; }
    .filter-btn:hover { border-color: var(--subtle); color: var(--text); }
    .filter-btn.active { border-color: var(--accent); color: var(--accent); }
    .post-list { padding: 0 0 5rem; }
    .post-item { display: grid; grid-template-columns: 120px 1fr 100px; align-items: start; gap: 2rem; padding: 1.5rem 0; border-bottom: 0.5px solid var(--border); transition: all 0.15s; }
    .post-item:hover .post-item-title { color: var(--accent); }
    .post-item-date { font-family: var(--mono); font-size: 11px; color: var(--dim); padding-top: 3px; }
    .post-item-main {}
    .post-item-tag { font-family: var(--mono); font-size: 9px; color: var(--accent); letter-spacing: 0.12em; text-transform: uppercase; margin-bottom: 0.4rem; }
    .post-item-title { font-size: 15px; font-weight: 500; color: var(--text); line-height: 1.4; margin-bottom: 0.4rem; transition: color 0.2s; }
    .post-item-desc { font-size: 13px; font-weight: 300; color: var(--muted); line-height: 1.6; }
    .post-item-arrow { font-family: var(--mono); font-size: 11px; color: var(--dim); text-align: right; padding-top: 3px; transition: color 0.2s; }
    .post-item:hover .post-item-arrow { color: var(--accent); }
    .post-count { font-family: var(--mono); font-size: 10px; color: var(--dim); letter-spacing: 0.08em; padding: 1.25rem 0 0; }
    footer { padding: 2rem 0; border-top: 0.5px solid var(--border); background: var(--surface); transition: var(--transition); }
    .footer-inner { max-width: 1100px; margin: 0 auto; padding: 0 3rem; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 1rem; }
    .footer-left { font-family: var(--mono); font-size: 11px; color: var(--muted); }
    .footer-links { display: flex; gap: 1.75rem; list-style: none; }
    .footer-links a { font-family: var(--mono); font-size: 11px; color: var(--muted); transition: color 0.2s; }
    .footer-links a:hover { color: var(--accent); }
    @media (max-width: 768px) {
      .container { padding: 0 1.5rem; } .nav-inner { padding: 1rem 1.5rem; } .nav-links { gap: 1.25rem; }
      .page-header { padding: 3rem 0 2rem; }
      .post-item { grid-template-columns: 1fr; gap: 0.4rem; }
      .post-item-date { order: 3; } .post-item-arrow { display: none; }
      .footer-inner { padding: 0 1.5rem; flex-direction: column; align-items: flex-start; }
    }
    @media (prefers-reduced-motion: reduce) { * { transition: none; } }
  </style>
</head>
<body>
  <script>
    (function() {
      const saved = localStorage.getItem('theme');
      const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
      if (saved === 'dark' || (!saved && prefersDark)) document.body.classList.add('dark');
    })();
  </script>
  <nav>
    <div class="nav-inner">
      <div class="nav-left">
        <a href="/" class="nav-logo">chamb<span>.</span>dev</a>
        <ul class="nav-links">
          <li><a href="/writing/" class="active">writing</a></li>
          <li><a href="/#projects">projects</a></li>
          <li><a href="/resume.html">resume</a></li>
        </ul>
      </div>
      <button class="theme-toggle" onclick="toggleTheme()" aria-label="Toggle dark mode">
        <svg class="icon-moon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>
        <svg class="icon-sun" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg>
      </button>
    </div>
  </nav>
  <div class="container">
    <header class="page-header">
      <h1 class="page-title">Writing<span>.</span></h1>
      <p class="page-desc">Cloud security, AWS, compliance engineering, and the transition from healthcare IT to cloud infrastructure.</p>
    </header>
    <div class="filter-bar">
      <button class="filter-btn active" onclick="filterPosts('all', this)">All</button>
      <button class="filter-btn" onclick="filterPosts('personal', this)">Personal</button>
      <button class="filter-btn" onclick="filterPosts('academic', this)">Academic</button>
      <button class="filter-btn" onclick="filterPosts('builder', this)">Builder</button>
      <button class="filter-btn" onclick="filterPosts('architecture', this)">Architecture</button>
      <button class="filter-btn" onclick="filterPosts('compliance', this)">Compliance</button>
      <button class="filter-btn" onclick="filterPosts('serverless', this)">Serverless</button>
      <button class="filter-btn" onclick="filterPosts('grc', this)">GRC</button>
    </div>
    <div class="post-list" id="post-list">
'''

FOOTER = '''
    </div>
    <div class="post-count" id="post-count">{COUNT}</div>
  </div>
  <footer>
    <div class="footer-inner">
      <div class="footer-left">Chris Chambers R.T.(R) (ARRT) &nbsp;&middot;&nbsp; M.S. Cybersecurity</div>
      <ul class="footer-links">
        <li><a href="https://github.com/chambsec" target="_blank" rel="noopener">GitHub</a></li>
        <li><a href="https://linkedin.com/in/chambsec" target="_blank" rel="noopener">LinkedIn</a></li>
        <li><a href="https://x.com/chambsec" target="_blank" rel="noopener">X</a></li>
        <li><a href="/resume.html">Resume</a></li>
      </ul>
    </div>
  </footer>
  <script>
    function toggleTheme() {
      const isDark = document.body.classList.toggle('dark');
      localStorage.setItem('theme', isDark ? 'dark' : 'light');
    }
    function filterPosts(tag, btn) {
      document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      const posts = document.querySelectorAll('.post-item');
      let visible = 0;
      posts.forEach(post => {
        if (tag === 'all' || post.dataset.tag === tag) {
          post.style.display = 'grid';
          visible++;
        } else {
          post.style.display = 'none';
        }
      });
      document.getElementById('post-count').textContent = visible + ' post' + (visible !== 1 ? 's' : '');
    }
  </script>
</body>
</html>'''


# ---------------------------------------------------------------------------
# Card builder
# ---------------------------------------------------------------------------

def _card(article):
    slug  = escape(article['slug'])
    title = escape(article.get('title', ''))
    tag   = escape(article.get('tag', 'writing'))
    date  = escape(article.get('date', ''))
    desc  = escape(article.get('description', ''))
    return (
        '      <a href="/writing/' + slug + '/" class="post-item" data-tag="' + tag + '">\n'
        '        <div class="post-item-date">' + date + '</div>\n'
        '        <div class="post-item-main">\n'
        '          <div class="post-item-tag">' + tag.capitalize() + '</div>\n'
        '          <div class="post-item-title">' + title + '</div>\n'
        '          <div class="post-item-desc">' + desc + '</div>\n'
        '        </div>\n'
        '        <div class="post-item-arrow">&#8599;</div>\n'
        '      </a>'
    )


# ---------------------------------------------------------------------------
# Main handler
# ---------------------------------------------------------------------------

def handler(event, context):
    print('cc-index-generator: start')

    # 1. Fetch GitHub token
    token = _github_token()
    print('cc-index-generator: GitHub token loaded')

    # 2. Scan cc-writing-index for Published articles (with pagination)
    table = db.Table(INDEX_TABLE)
    resp = table.scan(FilterExpression=Attr('status').eq('Published'))
    articles = resp['Items']
    while 'LastEvaluatedKey' in resp:
        resp = table.scan(
            FilterExpression=Attr('status').eq('Published'),
            ExclusiveStartKey=resp['LastEvaluatedKey']
        )
        articles.extend(resp['Items'])

    def _parse_dt(iso_str):
        try:
            return datetime.fromisoformat(iso_str.replace('Z', '+00:00'))
        except Exception:
            return datetime.min.replace(tzinfo=timezone.utc)

    articles.sort(key=lambda x: _parse_dt(x.get('publishedAt', '')), reverse=True)
    count = len(articles)
    print(f'cc-index-generator: {count} Published articles found')

    # 3. Build HTML
    cards = '\n'.join(_card(a) for a in articles)
    count_label = str(count) + ' post' + ('s' if count != 1 else '')
    html_bytes = (HEADER + cards + FOOTER.replace('{COUNT}', count_label)).encode('utf-8')

    # 4. Write to S3
    s3c.put_object(
        Bucket=BUCKET,
        Key='writing/index.html',
        Body=html_bytes,
        ContentType='text/html',
        CacheControl='no-cache',
    )
    print('cc-index-generator: S3 write done')

    # 5. Commit to GitHub (non-fatal — S3 is source of truth for chamb.dev)
    try:
        commit_sha = _github_put(
            token,
            'writing/index.html',
            html_bytes,
            'writing: regenerate index (' + count_label + ')'
        )
        print('cc-index-generator: GitHub commit sha=' + commit_sha)
    except Exception as github_err:
        print('WARN: cc-index-generator: GitHub PUT failed (non-fatal):', github_err)

    # 6. Invalidate CloudFront /writing/* (always runs — S3 write completed above)
    cf.create_invalidation(
        DistributionId=CF_DIST,
        InvalidationBatch={
            'Paths': {'Quantity': 1, 'Items': ['/writing/*']},
            'CallerReference': str(uuid.uuid4()),
        }
    )
    print('cc-index-generator: CloudFront /writing/* invalidated')

    print(f'cc-index-generator: done — {count_label} written to chamb.dev/writing/')
    return {'ok': True, 'count': count}
