# shortlink

A URL shortener at `https://shortlink.hakt.tech`. Creating a link requires an AWS signature. Visiting a short link redirects to the stored URL. Opening `/` shows a landing page for Zackary Frazier's URL shortener.

`POST /` stores a target URL and returns a 6-character token. `GET /{token}` responds with `301` and a `Location` header. Tokens are random and stored in DynamoDB. CloudFront serves `shortlink.hakt.tech`, returns the landing page for `GET /` and other non-token paths, and rate-limits viewers. API Gateway only accepts redirect traffic that came through that distribution.

## Layout

| Path | Role |
|---|---|
| `shortlink/shortlink_stack.py` | CDK stack |
| `shortlink/lambda/register_link` | `POST /`, IAM auth |
| `shortlink/lambda/consume_link` | `GET /{token}`, returns the redirect |
| `shortlink/lambda/verify_origin` | Checks the CloudFront origin header |
| `shortlink/cloudfront/reject_bare_path.js` | Serves the landing page for `GET` paths that are not a token |
| `shortlink/cloudfront/landing.html` | Landing page inlined into the CloudFront function |

## Setup

The stack deploys in `us-east-1`. The CloudFront certificate and the web ACL both have to live there. The certificate ARN and the domain name are set in `shortlink/shortlink_stack.py`. DNS for `shortlink.hakt.tech` is a CNAME to the distribution, DNS-only, so viewers reach CloudFront rather than Cloudflare.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
pip install python-dotenv
```

Create a `.env` file in the repository root. It is gitignored.

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

```
ORIGIN_VERIFY_SECRET=<that value>
```

CDK reads it when synthesizing. The same value is sent by CloudFront and checked by the origin authorizer. Bootstrap the account once:

```bash
cdk bootstrap --region us-east-1
cdk deploy --region us-east-1
```

## API

Create a link with [awscurl](https://github.com/okigan/awscurl). The caller needs `execute-api:Invoke` in the API account. `--region` is `us-east-1` because that is where the API is deployed, even though the URL is the custom domain.

```bash
awscurl --profile <profile> --service execute-api --region us-east-1 \
  -X POST \
  -H "content-type: application/json" \
  -d '{"target_url":"https://example.com"}' \
  "https://shortlink.hakt.tech/"
```

```json
{"token": "aB3xY9"}
```

Open `https://shortlink.hakt.tech/` for the landing page. It explains that this is Zackary Frazier's URL shortener and links to [the write-up](https://www.hakt.tech/blog/build-your-own-url-shortener) and to [https://www.hakt.tech](https://www.hakt.tech). Other `GET` paths that are not a six-character token also receive that page at CloudFront. There is no public form for creating links.

Open `https://shortlink.hakt.tech/aB3xY9` to follow a short link. A well-formed token that is not in the table is a `404`.

## Commands

* `cdk synth` emit the CloudFormation template
* `cdk diff` compare the deployed stack with the current code
* `cdk deploy --region us-east-1` deploy

## CI

Pull requests run the unit tests. A push to `main` deploys `ShortlinkStack` in `us-east-1`. The deploy job assumes `shortlink-github-deploy` through GitHub OIDC. It needs the repository secrets `AWS_ROLE_ARN` and `ORIGIN_VERIFY_SECRET`.
