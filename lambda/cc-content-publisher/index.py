import json, boto3, re, uuid, os, urllib.request, urllib.error, base64
from datetime import datetime, timezone
from html import escape
from boto3.dynamodb.conditions import Attr

BUCKET = os.environ.get('BUCKET', 'chambsec-resume')
CF_DIST = os.environ.get('CF_DIST', 'E15STNEPORHNJV')
NOTIFY = os.environ.get('NOTIFY', 'chambersjamar@gmail.com')
GITHUB_REPO = os.environ.get('GITHUB_REPO', 'chambsec/cloud-resume-challenge')
GITHUB_SECRET = os.environ.get('GITHUB_SECRET', 'dbd/dev/github')
TABLE = 'cc-content'
INDEX_TABLE = 'cc-writing-index'
INDEX_GEN_ARN = os.environ.get('INDEX_GEN_ARN', 'arn:aws:lambda:us-east-1:260492119410:function:cc-index-generator')

db = boto3.resource('dynamodb', region_name='us-east-1')
s3c = boto3.client('s3', region_name='us-east-1')
cf = boto3.client('cloudfront', region_name='us-east-1')
ses = boto3.client('ses', region_name='us-east-1')
eb = boto3.client('events', region_name='us-east-1')
sm = boto3.client('secretsmanager', region_name='us-east-1')
lc = boto3.client('lambda', region_name='us-east-1')

WRITING_INDEX_HEADER = r'''<!DOCTYPE html>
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

    body {
      background: var(--bg);
      color: var(--text);
      font-family: var(--sans);
      font-size: 15px;
      line-height: 1.7;
      -webkit-font-smoothing: antialiased;
      transition: var(--transition);
    }

    a { color: inherit; text-decoration: none; }

    .container {
      max-width: 1100px;
      margin: 0 auto;
      padding: 0 3rem;
    }

    nav {
      position: sticky;
      top: 0;
      z-index: 100;
      background: var(--bg);
      border-bottom: 0.5px solid var(--border);
      transition: var(--transition);
    }

    .nav-inner {
      max-width: 1100px;
      margin: 0 auto;
      padding: 1.25rem 3rem;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }

    .nav-left { display: flex; align-items: center; gap: 2.5rem; }

    .nav-logo {
      font-family: var(--mono);
      font-size: 14px;
      font-weight: 700;
      color: var(--text);
    }

    .nav-logo span { color: var(--accent); }

    .nav-links { display: flex; gap: 2rem; list-style: none; }

    .nav-links a {
      font-family: var(--mono);
      font-size: 12px;
      color: var(--muted);
      letter-spacing: 0.04em;
      transition: color 0.2s;
    }

    .nav-links a:hover { color: var(--text); }
    .nav-links a.active { color: var(--accent); }

    .theme-toggle {
      background: none;
      border: 0.5px solid var(--border);
      color: var(--muted);
      cursor: pointer;
      width: 32px;
      height: 32px;
      display: flex;
      align-items: center;
      justify-content: center;
      transition: border-color 0.2s, color 0.2s;
    }

    .theme-toggle:hover { border-color: var(--accent); color: var(--accent); }
    .icon-sun  { display: none; }
    .icon-moon { display: block; }
    body.dark .icon-sun  { display: block; }
    body.dark .icon-moon { display: none; }

    .page-header {
      padding: 4rem 0 3rem;
      border-bottom: 0.5px solid var(--border);
    }

    .page-title {
      font-family: var(--mono);
      font-size: clamp(2rem, 4vw, 3rem);
      font-weight: 700;
      line-height: 1.1;
      letter-spacing: -0.02em;
      color: var(--text);
      margin-bottom: 0.75rem;
    }

    .page-title span { color: var(--accent); }

    .page-desc {
      font-size: 15px;
      font-weight: 300;
      color: var(--muted);
      max-width: 480px;
    }

    .filter-bar {
      display: flex;
      gap: 6px;
      padding: 1.5rem 0;
      border-bottom: 0.5px solid var(--border);
      flex-wrap: wrap;
    }

    .filter-btn {
      font-family: var(--mono);
      font-size: 10px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      padding: 4px 12px;
      border: 0.5px solid var(--border);
      color: var(--muted);
      background: none;
      cursor: pointer;
      transition: all 0.15s;
    }

    .filter-btn:hover { border-color: var(--subtle); color: var(--text); }
    .filter-btn.active { border-color: var(--accent); color: var(--accent); }

    .post-list { padding: 0 0 5rem; }

    .post-item {
      display: grid;
      grid-template-columns: 120px 1fr 100px;
      align-items: start;
      gap: 2rem;
      padding: 1.5rem 0;
      border-bottom: 0.5px solid var(--border);
      transition: all 0.15s;
    }

    .post-item:hover .post-item-title { color: var(--accent); }

    .post-item-date {
      font-family: var(--mono);
      font-size: 11px;
      color: var(--dim);
      padding-top: 3px;
    }

    .post-item-main {}

    .post-item-tag {
      font-family: var(--mono);
      font-size: 9px;
      color: var(--accent);
      letter-spacing: 0.12em;
      text-transform: uppercase;
      margin-bottom: 0.4rem;
    }

    .post-item-title {
      font-size: 15px;
      font-weight: 500;
      color: var(--text);
      line-height: 1.4;
      margin-bottom: 0.4rem;
      transition: color 0.2s;
    }

    .post-item-desc {
      font-size: 13px;
      font-weight: 300;
      color: var(--muted);
      line-height: 1.6;
    }

    .post-item-arrow {
      font-family: var(--mono);
      font-size: 11px;
      color: var(--dim);
      text-align: right;
      padding-top: 3px;
      transition: color 0.2s;
    }

    .post-item:hover .post-item-arrow { color: var(--accent); }

    .post-count {
      font-family: var(--mono);
      font-size: 10px;
      color: var(--dim);
      letter-spacing: 0.08em;
      padding: 1.25rem 0 0;
    }

    footer {
      padding: 2rem 0;
      border-top: 0.5px solid var(--border);
      background: var(--surface);
      transition: var(--transition);
    }

    .footer-inner {
      max-width: 1100px;
      margin: 0 auto;
      padding: 0 3rem;
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 1rem;
    }

    .footer-left {
      font-family: var(--mono);
      font-size: 11px;
      color: var(--muted);
    }

    .footer-links { display: flex; gap: 1.75rem; list-style: none; }

    .footer-links a {
      font-family: var(--mono);
      font-size: 11px;
      color: var(--muted);
      transition: color 0.2s;
    }

    .footer-links a:hover { color: var(--accent); }

    @media (max-width: 768px) {
      .container { padding: 0 1.5rem; }
      .nav-inner { padding: 1rem 1.5rem; }
      .nav-links { gap: 1.25rem; }
      .page-header { padding: 3rem 0 2rem; }
      .post-item { grid-template-columns: 1fr; gap: 0.4rem; }
      .post-item-date { order: 3; }
      .post-item-arrow { display: none; }
      .footer-inner { padding: 0 1.5rem; flex-direction: column; align-items: flex-start; }
    }

    @media (prefers-reduced-motion: reduce) {
      * { transition: none; }
    }
  </style>
</head>
<body>

  <script>
    (function() {
      const saved = localStorage.getItem('theme');
      const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
      if (saved === 'dark' || (!saved && prefersDark)) {
        document.body.classList.add('dark');
      }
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

WRITING_INDEX_FOOTER = r'''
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


def get_github_token():
    secret = sm.get_secret_value(SecretId=GITHUB_SECRET)['SecretString']
    try:
        return json.loads(secret)['token']
    except Exception:
        return secret.strip()


def github_get_sha(token, path):
    url = 'https://api.github.com/repos/' + GITHUB_REPO + '/contents/' + path
    req = urllib.request.Request(
        url,
        headers={
            'Authorization': 'token ' + token,
            'User-Agent': 'cc-content-publisher',
            'Accept': 'application/vnd.github.v3+json',
        }
    )
    try:
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read()).get('sha')
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def github_put_file(token, path, content_bytes, message):
    sha = github_get_sha(token, path)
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
            'User-Agent': 'cc-content-publisher',
            'Accept': 'application/vnd.github.v3+json',
        },
        method='PUT'
    )
    with urllib.request.urlopen(req) as r:
        resp = json.loads(r.read())
        return resp.get('commit', {}).get('sha', '')


def github_get_content(token, path):
    """Return decoded UTF-8 content of a file from GitHub."""
    url = 'https://api.github.com/repos/' + GITHUB_REPO + '/contents/' + path
    req = urllib.request.Request(
        url,
        headers={
            'Authorization': 'token ' + token,
            'User-Agent': 'cc-content-publisher',
            'Accept': 'application/vnd.github.v3+json',
        }
    )
    with urllib.request.urlopen(req) as r:
        data = json.loads(r.read())
        return base64.b64decode(data['content'].replace('\n', '')).decode('utf-8')


def github_delete_file(token, path, message):
    sha = github_get_sha(token, path)
    if sha is None:
        print('WARN: github_delete_file: file not found at', path)
        return
    url = 'https://api.github.com/repos/' + GITHUB_REPO + '/contents/' + path
    body = {'message': message, 'sha': sha}
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode('utf-8'),
        headers={
            'Authorization': 'token ' + token,
            'Content-Type': 'application/json',
            'User-Agent': 'cc-content-publisher',
            'Accept': 'application/vnd.github.v3+json',
        },
        method='DELETE'
    )
    with urllib.request.urlopen(req) as r:
        json.loads(r.read())
    print('step: github deleted ' + path)


def slugify(t):
    return re.sub(r'-+', '-', re.sub(r'[^a-z0-9]+', '-', t.lower())).strip('-')


def write_to_index_table(slug, title, tags, description, pub_iso):
    """Write or update an article's metadata in cc-writing-index."""
    tag = tags[0].lower() if tags else 'writing'
    d = datetime.fromisoformat(pub_iso.replace('Z', '+00:00'))
    date_str = d.strftime('%b') + ' ' + str(d.day) + ', ' + d.strftime('%Y')
    db.Table(INDEX_TABLE).put_item(Item={
        'slug': slug,
        'title': title,
        'tag': tag,
        'date': date_str,
        'description': description,
        'status': 'Published',
        'publishedAt': pub_iso,
    })
    print('step: wrote to cc-writing-index slug=' + slug)


def remove_from_index_table(slug):
    """Remove an article from cc-writing-index."""
    db.Table(INDEX_TABLE).delete_item(Key={'slug': slug})
    print('step: removed from cc-writing-index slug=' + slug)


def invoke_index_generator():
    """Invoke cc-index-generator synchronously to rebuild writing/index.html."""
    resp = lc.invoke(
        FunctionName=INDEX_GEN_ARN,
        InvocationType='RequestResponse',
        Payload=b'{}'
    )
    result = json.loads(resp['Payload'].read())
    print('step: cc-index-generator result=' + json.dumps(result))
    return result


def fmt_short(iso):
    d = datetime.fromisoformat(iso.replace('Z', '+00:00'))
    return d.strftime('%b') + ' ' + str(d.day) + ', ' + d.strftime('%Y')


def fmt_long(iso):
    d = datetime.fromisoformat(iso.replace('Z', '+00:00'))
    return d.strftime('%B') + ' ' + str(d.day) + ', ' + d.strftime('%Y')


def body_to_html(body):
    sections = re.split(r'\n---+\n|---+\n|^---+$', body.strip(), flags=re.MULTILINE)
    html_sections = []
    for sec in sections:
        paras = []
        for p in re.split(r'\n\n+', sec.strip()):
            p = p.strip()
            if p:
                paras.append('      <p>' + escape(p) + '</p>')
        if paras:
            html_sections.append('\n'.join(paras))
    return '\n      <hr class="post-divider">\n'.join(html_sections)


def make_post_html(item, slug, pub_iso):
    title = escape(item.get('title', ''))
    tags = item.get('tags', [])
    tag = escape(tags[0].capitalize()) if tags else 'Writing'
    date_long = fmt_long(pub_iso)
    body_html = body_to_html(item.get('body', ''))

    return '''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="description" content="''' + title + '''">
  <meta property="og:title" content="''' + title + ''' -- Chris Chambers">
  <meta property="og:description" content="''' + title + '''">
  <meta property="og:url" content="https://chamb.dev/writing/''' + slug + '''">
  <meta name="twitter:card" content="summary">
  <title>''' + title + ''' -- Chris Chambers</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;700&family=Inter:wght@300;400;500&display=swap" rel="stylesheet">
  <style>
    *, *::before, *::after { margin: 0; padding: 0; box-sizing: border-box; }
    html { scroll-behavior: smooth; }
    :root {
      --bg: #F5F4F0; --surface: #EEECEA; --border: #D4D2CE; --text: #1A1C1B;
      --muted: #888B89; --subtle: #4A4D4C; --dim: #AAAEAD;
      --accent: #C8391D; --accent-dk: #A82E16;
      --mono: 'JetBrains Mono', monospace; --sans: 'Inter', sans-serif;
      --transition: background 0.25s ease, color 0.25s ease, border-color 0.25s ease;
    }
    body.dark {
      --bg: #252420; --surface: #2E2D29; --border: #3A3935; --text: #E8E6E0;
      --muted: #6B6B68; --subtle: #A8A6A0; --dim: #555552;
      --accent: #E04B2A; --accent-dk: #C83D20;
    }
    body { background: var(--bg); color: var(--text); font-family: var(--sans); font-size: 16px; line-height: 1.8; -webkit-font-smoothing: antialiased; transition: var(--transition); }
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
    .theme-toggle { background: none; border: 0.5px solid var(--border); color: var(--muted); cursor: pointer; width: 32px; height: 32px; display: flex; align-items: center; justify-content: center; transition: border-color 0.2s, color 0.2s; }
    .theme-toggle:hover { border-color: var(--accent); color: var(--accent); }
    .icon-sun { display: none; } .icon-moon { display: block; }
    body.dark .icon-sun { display: block; } body.dark .icon-moon { display: none; }
    .post-header { padding: 4rem 0 3rem; border-bottom: 0.5px solid var(--border); }
    .post-tag { font-family: var(--mono); font-size: 10px; color: var(--accent); letter-spacing: 0.14em; text-transform: uppercase; margin-bottom: 1rem; }
    .post-title { font-family: var(--mono); font-size: clamp(2rem, 4vw, 3rem); font-weight: 700; line-height: 1.1; letter-spacing: -0.02em; color: var(--text); margin-bottom: 1.25rem; }
    .post-meta { font-family: var(--mono); font-size: 11px; color: var(--muted); letter-spacing: 0.04em; }
    .post-body { max-width: 680px; padding: 3rem 0 5rem; }
    .post-body p { font-size: 16px; font-weight: 300; color: var(--subtle); line-height: 1.9; margin-bottom: 1.5rem; }
    .post-body p:last-child { margin-bottom: 0; }
    .post-divider { border: none; border-top: 0.5px solid var(--border); margin: 2.5rem 0; }
    .back-link { display: inline-flex; align-items: center; gap: 6px; font-family: var(--mono); font-size: 11px; color: var(--muted); letter-spacing: 0.06em; margin-bottom: 3rem; transition: color 0.2s; padding-top: 2rem; }
    .back-link:hover { color: var(--accent); }
    footer { padding: 2rem 0; border-top: 0.5px solid var(--border); background: var(--surface); transition: var(--transition); }
    .footer-inner { max-width: 1100px; margin: 0 auto; padding: 0 3rem; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 1rem; }
    .footer-left { font-family: var(--mono); font-size: 11px; color: var(--muted); }
    .footer-links { display: flex; gap: 1.75rem; list-style: none; }
    .footer-links a { font-family: var(--mono); font-size: 11px; color: var(--muted); transition: color 0.2s; }
    .footer-links a:hover { color: var(--accent); }
    @media (max-width: 768px) { .container { padding: 0 1.5rem; } .nav-inner { padding: 1rem 1.5rem; } .post-header { padding: 3rem 0 2rem; } .post-body { padding: 2rem 0 4rem; } .footer-inner { padding: 0 1.5rem; flex-direction: column; align-items: flex-start; } }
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
          <li><a href="/writing/">writing</a></li>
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
    <a href="/writing/" class="back-link">
      <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="19" y1="12" x2="5" y2="12"/><polyline points="12 19 5 12 12 5"/></svg>
      Writing
    </a>
    <header class="post-header">
      <div class="post-tag">''' + tag + '''</div>
      <h1 class="post-title">''' + title + '''</h1>
      <div class="post-meta">Chris Chambers &nbsp;&middot;&nbsp; ''' + date_long + '''</div>
    </header>
    <article class="post-body">
''' + body_html + '''
    </article>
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
  </script>
</body>
</html>'''


def make_post_card(item, slug, pub_iso):
    title = escape(item.get('title', ''))
    tags = item.get('tags', [])
    tag = escape(tags[0].capitalize()) if tags else 'Writing'
    data_tag = re.sub(r'[^a-z0-9-]', '', tags[0].lower()) if tags else 'writing'
    desc = item.get('description', '')
    if not desc:
        body = item.get('body', '')
        first_para = re.split(r'\n\n|\n---', body.strip())[0].strip()[:200]
        desc = first_para
    desc = escape(desc)
    date_str = fmt_short(pub_iso)
    return (
        '      <a href="/writing/' + slug + '/" class="post-item" data-tag="' + data_tag + '">\n'
        '        <div class="post-item-date">' + date_str + '</div>\n'
        '        <div class="post-item-main">\n'
        '          <div class="post-item-tag">' + tag + '</div>\n'
        '          <div class="post-item-title">' + title + '</div>\n'
        '          <div class="post-item-desc">' + desc + '</div>\n'
        '        </div>\n'
        '        <div class="post-item-arrow">&#8599;</div>\n'
        '      </a>'
    )


def build_index_html(articles):
    """Build complete writing/index.html from a list of Published article items.
    Sorts articles newest-first before rendering.
    """
    sorted_articles = sorted(articles, key=lambda x: x.get('publishedAt', ''), reverse=True)
    cards = '\n'.join(
        make_post_card(item, item['slug'], item['publishedAt'])
        for item in sorted_articles
        if item.get('slug') and item.get('publishedAt')
    )
    count = len([a for a in articles if a.get('slug') and a.get('publishedAt')])
    count_label = str(count) + ' post' + ('s' if count != 1 else '')
    return WRITING_INDEX_HEADER + cards + WRITING_INDEX_FOOTER.replace('{COUNT}', count_label)


def rebuild_writing_index(github_token):
    """Scan DynamoDB for all Published articles, regenerate writing/index.html
    from scratch, write to S3 + GitHub, invalidate CloudFront /writing/*.
    Returns the count of published articles written.
    """
    table = db.Table(TABLE)
    resp = table.scan(FilterExpression=Attr('status').eq('Published'))
    articles = resp['Items']
    while 'LastEvaluatedKey' in resp:
        resp = table.scan(
            FilterExpression=Attr('status').eq('Published'),
            ExclusiveStartKey=resp['LastEvaluatedKey']
        )
        articles.extend(resp['Items'])

    articles.sort(key=lambda x: x.get('publishedAt', ''), reverse=True)
    print('rebuild_writing_index: found ' + str(len(articles)) + ' Published articles')

    html_bytes = build_index_html(articles).encode('utf-8')

    s3c.put_object(
        Bucket=BUCKET,
        Key='writing/index.html',
        Body=html_bytes,
        ContentType='text/html',
        CacheControl='no-cache'
    )
    print('rebuild_writing_index: S3 write done')

    github_put_file(
        github_token,
        'writing/index.html',
        html_bytes,
        'writing: regenerate index (' + str(len(articles)) + ' posts)'
    )
    print('rebuild_writing_index: GitHub commit done')

    cf.create_invalidation(
        DistributionId=CF_DIST,
        InvalidationBatch={
            'Paths': {'Quantity': 1, 'Items': ['/writing/*']},
            'CallerReference': str(uuid.uuid4())
        }
    )
    print('rebuild_writing_index: CloudFront /writing/* invalidated')

    return len(articles)


def delete_content(event, github_token):
    slug = event.get('slug', '')
    title = event.get('title', slug)
    if not slug:
        print('ERROR: delete_content: missing slug in event')
        return {'statusCode': 400, 'body': 'Missing slug'}

    print('delete: slug=' + slug)

    try:
        s3c.delete_object(Bucket=BUCKET, Key='writing/' + slug + '/index.html')
        print('step: s3 delete writing/' + slug + '/index.html')
    except Exception as e:
        print('WARN: s3 delete failed (non-fatal):', e)

    try:
        github_delete_file(github_token, 'writing/' + slug + '/index.html', 'writing: delete ' + title)
    except Exception as e:
        print('WARN: github delete failed (non-fatal):', e)

    cf.create_invalidation(
        DistributionId=CF_DIST,
        InvalidationBatch={
            'Paths': {'Quantity': 1, 'Items': ['/writing/' + slug + '/*']},
            'CallerReference': str(uuid.uuid4())
        }
    )
    print('step: cloudfront invalidation created for /writing/' + slug + '/*')

    remove_from_index_table(slug)
    try:
        invoke_index_generator()
    except Exception as e:
        print('WARN: invoke_index_generator failed (non-fatal):', e)

    cf.create_invalidation(
        DistributionId=CF_DIST,
        InvalidationBatch={
            'Paths': {'Quantity': 1, 'Items': ['/writing/*']},
            'CallerReference': str(uuid.uuid4())
        }
    )
    print('step: cloudfront invalidation created for /writing/*')

    return {'statusCode': 200, 'body': json.dumps({'deleted': slug})}


def republish_content(event, github_token):
    content_id = event.get('contentId')
    if not content_id:
        return {'statusCode': 400, 'body': 'Missing contentId'}

    print('republish: contentId=' + content_id)

    table = db.Table(TABLE)
    resp = table.get_item(Key={'contentId': content_id})
    item = resp.get('Item')
    if not item:
        print('ERROR: article not found for contentId=' + content_id)
        return {'statusCode': 404, 'body': 'Article not found'}

    slug = item.get('slug') or slugify(item.get('title', 'untitled'))
    pub_iso = item.get('publishedAt') or datetime.now(timezone.utc).isoformat()

    print('republish: slug=' + slug)

    post_html_bytes = make_post_html(item, slug, pub_iso).encode('utf-8')
    s3c.put_object(
        Bucket=BUCKET,
        Key='writing/' + slug + '/index.html',
        Body=post_html_bytes,
        ContentType='text/html',
        CacheControl='no-cache'
    )
    print('step: s3 put writing/' + slug + '/index.html (republish)')

    commit_sha = github_put_file(
        github_token,
        'writing/' + slug + '/index.html',
        post_html_bytes,
        'writing: republish ' + item.get('title', slug)
    )
    print('step: github put writing/' + slug + '/index.html sha=' + commit_sha)

    cf.create_invalidation(
        DistributionId=CF_DIST,
        InvalidationBatch={
            'Paths': {'Quantity': 1, 'Items': ['/writing/' + slug + '/*']},
            'CallerReference': str(uuid.uuid4())
        }
    )
    print('step: cloudfront invalidation created for republish')

    now = datetime.now(timezone.utc).isoformat()
    table.update_item(
        Key={'contentId': content_id},
        UpdateExpression='SET updatedAt = :upd',
        ExpressionAttributeValues={':upd': now}
    )
    print('done: republished at https://chamb.dev/writing/' + slug + '/')
    return {'statusCode': 200, 'body': json.dumps({'slug': slug, 'url': 'https://chamb.dev/writing/' + slug + '/'})}


def handler(event, context):
    print('event:', json.dumps({k: v for k, v in event.items() if k != 'body'}))

    print('step: loading GitHub token from', GITHUB_SECRET)
    github_token = get_github_token()
    print('step: GitHub token loaded')

    action = event.get('action', '')

    if action == 'delete':
        return delete_content(event, github_token)

    if action == 'republish':
        return republish_content(event, github_token)

    content_id = event.get('contentId')
    if not content_id:
        print('ERROR: missing contentId in event:', json.dumps(event))
        return {'statusCode': 400, 'body': 'Missing contentId'}

    print('start: contentId=' + content_id)

    # Load article from DynamoDB — fatal if missing
    table = db.Table(TABLE)
    resp = table.get_item(Key={'contentId': content_id})
    item = resp.get('Item')
    if not item:
        print('ERROR: article not found for contentId=' + content_id)
        return {'statusCode': 404, 'body': 'Article not found'}

    title = item.get('title', 'untitled')
    slug = slugify(title)
    pub_iso = datetime.now(timezone.utc).isoformat()
    print('publishing: title=' + title + ' slug=' + slug)

    # Generate post HTML
    post_html_bytes = make_post_html(item, slug, pub_iso).encode('utf-8')
    s3_post_key = 'writing/' + slug + '/index.html'

    # Write post HTML to S3
    print('step: s3 put ' + s3_post_key)
    s3c.put_object(
        Bucket=BUCKET,
        Key=s3_post_key,
        Body=post_html_bytes,
        ContentType='text/html',
        CacheControl='no-cache'
    )
    print('step: s3 post written')

    # Commit post HTML to GitHub
    print('step: github put writing/' + slug + '/index.html')
    commit_sha = github_put_file(
        github_token,
        'writing/' + slug + '/index.html',
        post_html_bytes,
        'writing: publish ' + title
    )
    print('step: github post committed sha=' + commit_sha)

    # Update DynamoDB status to Published (store description for index rebuild)
    print('step: dynamodb update status=Published')
    first_para = re.split(r'\n\n|\n---', item.get('body', '').strip())[0].strip()[:200]
    table.update_item(
        Key={'contentId': content_id},
        UpdateExpression='SET #s = :s, slug = :sl, publishedAt = :pub, updatedAt = :upd, description = :desc',
        ExpressionAttributeNames={'#s': 'status'},
        ExpressionAttributeValues={
            ':s': 'Published',
            ':sl': slug,
            ':pub': pub_iso,
            ':upd': pub_iso,
            ':desc': first_para
        }
    )
    print('step: dynamodb status=Published')

    # Invalidate CloudFront for the post's own path
    cf.create_invalidation(
        DistributionId=CF_DIST,
        InvalidationBatch={
            'Paths': {'Quantity': 1, 'Items': ['/writing/' + slug + '/*']},
            'CallerReference': str(uuid.uuid4())
        }
    )
    print('step: cloudfront post path invalidated')

    # Write metadata to cc-writing-index then invoke cc-index-generator
    first_para = re.split(r'\n\n|\n---', item.get('body', '').strip())[0].strip()[:200]
    write_to_index_table(slug, title, item.get('tags', []), first_para, pub_iso)
    invoke_index_generator()

    # SES notification — non-fatal
    try:
        ses.send_email(
            Source=NOTIFY,
            Destination={'ToAddresses': [NOTIFY]},
            Message={
                'Subject': {'Data': 'Published: ' + title},
                'Body': {'Text': {'Data': 'Published at https://chamb.dev/writing/' + slug + '/'}}
            }
        )
        print('step: ses email sent to ' + NOTIFY)
    except Exception as e:
        print('ERROR ses (non-fatal):', e)

    # Self-delete EventBridge rule — non-fatal
    rule_name = 'cc-pub-' + content_id
    try:
        eb.remove_targets(Rule=rule_name, Ids=['1'])
        eb.delete_rule(Name=rule_name)
        print('step: eventbridge rule deleted ' + rule_name)
    except Exception as e:
        print('ERROR eventbridge cleanup (non-fatal):', e)

    url = 'https://chamb.dev/writing/' + slug + '/'
    print('done: published at ' + url)
    return {'statusCode': 200, 'body': json.dumps({'slug': slug, 'url': url})}
