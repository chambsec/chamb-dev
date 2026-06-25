# chamb.dev

Personal brand infrastructure built on AWS. OAM Client 02.

chamb.dev is the public-facing writing platform for Chris Chambers. It publishes technical writing on cloud infrastructure, security engineering, and platform design. The site runs on a fully autonomous publishing pipeline: content written in the Command Center is scheduled, then automatically generated, deployed, indexed, and confirmed without any manual steps.

This repository is the production artifact of that platform. Every HTML file in the `docs/` directory was generated and committed by a Lambda function, not a human.

---

## What chamb.dev does

chamb.dev serves two purposes.

First, it is a working portfolio. It demonstrates infrastructure that was designed, built, and run by one person: Cloudflare DNS, ACM certificates, a CloudFront distribution with a custom SPA router Lambda, S3-backed static hosting, Cognito-protected admin tooling, a multi-function Lambda backend, DynamoDB persistence, EventBridge scheduling, and GitHub Actions CI/CD.

Second, it is the proof-of-concept deployment for Studio OAM's publishing platform. chamb.dev is OAM Client 02. The platform that powers it is the same platform being productized for other clients. Operating it at production scale forces every assumption to be tested against reality.

---

## Autonomous publishing pipeline

The pipeline runs without any manual deployment steps after a post is written and scheduled.

```
Writer schedules post in Command Center
        |
        v
EventBridge fires at the scheduled time
        |
        v
cc-content-publisher Lambda runs
        |
        +-- Reads post from DynamoDB
        +-- Generates HTML from post data
        +-- Writes HTML file to S3 (docs/ prefix)
        +-- Commits HTML file to GitHub via GitHub API
        +-- Invokes cc-index-generator (async)
        +-- Sends SES confirmation email
        |
        v
cc-index-generator Lambda runs
        |
        +-- Reads all published posts from DynamoDB
        +-- Rebuilds writing index page (index.html or writing/index.html)
        +-- Writes rebuilt index to S3
        +-- Commits rebuilt index to GitHub via GitHub API
        +-- Invalidates CloudFront distribution
```

The GitHub commit step is intentional. The repository is a permanent, versioned record of every publish event. The CloudFront invalidation ensures the CDN cache is cleared immediately after each deploy.

GitHub Actions CI/CD runs on every push. It syncs the `docs/` directory to the primary S3 bucket and issues a CloudFront invalidation. This covers manual edits and emergency patches pushed directly to the repository.

---

## Architecture

### DNS and certificates

**Cloudflare** handles DNS for the `chamb.dev` domain. Cloudflare was chosen for its DDoS protection, global anycast network, and zero-TTL propagation for rapid DNS changes. The DNS records point to the CloudFront distribution.

**AWS Certificate Manager (ACM)** issues the TLS certificate. The certificate is provisioned in `us-east-1` (required for CloudFront) and validated via DNS records in Cloudflare.

### CDN and routing

**CloudFront** serves the site. The distribution has two origins: the primary S3 bucket for static content and a fallback path for the SPA router.

**cc-spa-router** is a Lambda@Edge function attached to the CloudFront distribution's origin request event. It rewrites extensionless URL paths to the correct S3 keys. Without it, a request to `/writing/post-slug` would 404 because S3 only knows about `/writing/post-slug.html`. The router translates the request transparently.

### Storage

**S3** hosts all static assets. There are two buckets:

| Bucket | Purpose |
|--------|---------|
| `chamb-dev-website` | Public static files served through CloudFront |
| `chamb-dev-drafts` | Draft HTML previews, not publicly accessible |

Both buckets are fully private. CloudFront accesses the website bucket via OAC (Origin Access Control).

### Authentication

**Amazon Cognito** protects the Command Center at `/command`. A single user pool manages admin access. The Command Center uses PKCE OAuth flow: the browser initiates sign-in, Cognito issues an authorization code, and the page exchanges it for tokens. Tokens are stored in `localStorage` with client-side expiry validation.

The Command Center has no public sign-up. Admin accounts are created manually.

### API layer

**API Gateway (HTTP API v2)** routes requests from the Command Center to the Lambda backend. Routes:

| Method | Path | Handler | Auth |
|--------|------|---------|------|
| GET | `/posts` | cc-crud-handler | JWT |
| GET | `/posts/{id}` | cc-crud-handler | JWT |
| POST | `/posts` | cc-crud-handler | JWT |
| PUT | `/posts/{id}` | cc-crud-handler | JWT |
| DELETE | `/posts/{id}` | cc-crud-handler | JWT |
| POST | `/drafts/generate` | cc-draft-generator | JWT |
| POST | `/publish` | cc-content-publisher | JWT (manual trigger) |

HTTP API v2 was chosen over REST API for lower cost, faster cold starts, and native JWT authorization without a Lambda authorizer.

### Lambda functions

**cc-crud-handler** manages CRUD operations against DynamoDB. It handles post creation, reads, updates, and deletes. All writes validate the JWT from the Authorization header against the Cognito user pool before touching DynamoDB.

**cc-draft-generator** calls the Anthropic API to generate draft content from a title and topic prompt. It reads the Anthropic API key from Secrets Manager. Drafts are returned directly to the Command Center for review and editing before scheduling. Nothing is auto-published from this function.

**cc-content-publisher** is the core of the autonomous pipeline. It runs on a schedule via EventBridge, finds posts with a `scheduled_publish_at` timestamp in the past and status `scheduled`, generates the HTML file, writes it to S3, commits it to GitHub via the GitHub API, invokes cc-index-generator asynchronously, and sends a confirmation email via SES. It reads the GitHub token from Secrets Manager.

**cc-index-generator** rebuilds the writing index page from scratch by querying DynamoDB for all published posts, sorting by publish date, and generating a new `index.html`. It writes the rebuilt index to S3, commits it to GitHub, and invalidates the CloudFront distribution. It is invoked asynchronously by cc-content-publisher after each publish and can also be triggered manually via the Command Center.

All Lambda functions run Python 3.12. All use `us-east-1`.

### Data

**DynamoDB** stores posts in a single table with `postId` as the partition key. The table has two GSIs:

| GSI | Partition key | Sort key | Purpose |
|-----|--------------|----------|---------|
| `StatusDateIndex` | `status` | `scheduledPublishAt` | EventBridge query for scheduled posts |
| `SlugIndex` | `slug` | | URL slug deduplication |

All DynamoDB operations use `PAY_PER_REQUEST` billing.

### Scheduling

**EventBridge** fires the cc-content-publisher Lambda on a cron schedule every 15 minutes. The Lambda queries `StatusDateIndex` for posts with `status=scheduled` and `scheduledPublishAt <= now`. This means publish times are accurate to within 15 minutes, which is sufficient for non-breaking-news content.

EventBridge was chosen over a time-based trigger per post because it scales to any number of scheduled posts without creating new EventBridge rules for each one. One rule, one Lambda invocation, DynamoDB does the filtering.

### Email

**SES** sends two types of email: publish confirmations (sent to the site owner after a successful publish) and draft-ready notifications. Both use a verified SES identity. SES was chosen over third-party services because it is already in the AWS account, costs near zero at this volume, and requires no additional API key management.

### Secrets

**Secrets Manager** stores the GitHub personal access token (used by cc-content-publisher and cc-index-generator for GitHub API commits) and the Anthropic API key (used by cc-draft-generator). All Lambda execution roles have least-privilege IAM policies scoped to their specific secret ARNs.

### IAM

Every Lambda function has a dedicated IAM execution role. No role has more permissions than the function requires. The cc-content-publisher role, for example, can write to DynamoDB, write to S3, invoke cc-index-generator, send SES email, and read its specific Secrets Manager secret. It cannot read other secrets, write to other S3 buckets, or call other Lambda functions.

### CI/CD

**GitHub Actions** handles automated deployments. The workflow triggers on push to `main`. It syncs the `docs/` directory to S3 and creates a CloudFront invalidation. The workflow uses OIDC-based authentication with AWS (no long-lived access keys stored in GitHub secrets).

---

## Command Center

The Command Center at `chamb.dev/command` is a single-page admin interface built with vanilla JavaScript and no framework dependencies. It is protected by Cognito and requires a valid JWT to load content.

From the Command Center you can:

- Create and edit posts (title, slug, content, tags, publish time)
- Generate a draft outline via the Anthropic API
- Preview the generated HTML before scheduling
- Schedule a post for autonomous publish
- Trigger a manual publish immediately
- Regenerate the writing index on demand
- View publish history and post status

The Command Center reads and writes tokens to `localStorage`. It uses PKCE OAuth flow for authentication. All API calls include the JWT in the `Authorization: Bearer` header.

---

## Architecture diagram

`docs/architecture.svg` (add after first export from draw.io or equivalent)

---

## Studio OAM context

Studio OAM is a boutique infrastructure studio building publishing platforms for practitioners who want to own their infrastructure. chamb.dev is OAM Client 02.

The platform stack powering chamb.dev is the same stack being offered to clients. Running it at production scale on a live site that gets real traffic is not optional. The platform has to work before it can be sold.

OAM Client 01 is Denied By Default (dbd60.com), a cybersecurity newsletter platform on the same stack with a larger feature surface: multi-tier subscriber management, Stripe billing, ElevenLabs audio generation, PDF generation, and per-issue story assembly.

chamb.dev is intentionally leaner. It proves the core pipeline (write, schedule, auto-publish, index rebuild, CloudFront invalidation) works cleanly without the additional complexity of subscriber management.

---

## Repository structure

```
chamb-dev/
├── docs/                    # Generated HTML files (committed by Lambda)
│   ├── index.html           # Writing index, rebuilt by cc-index-generator
│   └── writing/             # Individual post HTML files
├── .github/
│   └── workflows/
│       └── deploy.yml       # S3 sync + CloudFront invalidation on push to main
├── README.md
└── CHANGELOG.md
```

The `docs/` directory is the deploy root. All files under it are served through CloudFront. The directory is managed by Lambda functions, not by humans directly.

---

## Local development

The Command Center is a static HTML file. To develop locally:

1. Clone the repository.
2. Open `docs/command.html` in a browser via a local server (not `file://`).
3. Update `CONFIG.redirectUri` in the page source to point to `http://localhost:PORT/command`.
4. Add `http://localhost:PORT/command` to the Cognito app client's allowed callback URLs.

No build step. No package manager. No bundler.

---

## Deployment

All production deploys happen automatically via GitHub Actions on push to `main`. Manual deploys are not required after initial infrastructure setup.

To bootstrap infrastructure from scratch:

1. Deploy CloudFormation stacks in order: foundation (S3, CloudFront), auth (Cognito, API Gateway), publishing (DynamoDB, Lambda, EventBridge).
2. Provision the ACM certificate in `us-east-1` and attach it to CloudFront.
3. Update Cloudflare DNS CNAME to point to the CloudFront distribution domain.
4. Store the GitHub token and Anthropic API key in Secrets Manager.
5. Push to `main` to trigger the first GitHub Actions deploy.
