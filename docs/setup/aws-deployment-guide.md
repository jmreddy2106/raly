# AWS Cloud Deployment Guide & Client Integration Formats

This guide covers deploying the Raly platform (FastAPI backend, PostgreSQL + `pgvector`, React Web UI, and Author Decision Notifications) to **AWS Cloud**, plus the standard API/data formats provided to journal and conference clients.

---

## 1. AWS Architecture Overview

- **Networking & Security**: VPC with public/private subnets, AWS WAF, Route 53 DNS, CloudFront CDN, IAM, KMS, and Secrets Manager.
- **Database**: Amazon RDS for PostgreSQL 16 with `pgvector` extension enabled (`001`–`004` migrations in `packages/database/migrations/`).
- **Storage**: Amazon S3 buckets for uploaded manuscripts, OA PDFs, and generated `.pdf` review reports (with KMS encryption and lifecycle policies).
- **Compute**: Amazon ECS (Fargate) running the FastAPI container (`apps/api/Dockerfile`) behind an Application Load Balancer (ALB).
- **Frontend**: React Web (`apps/web/dist`) hosted on Amazon S3 + CloudFront.
- **Notifications**: Amazon SES (`EMAIL_PROVIDER=ses`) for sending editorial decision emails to authors.
- **Monitoring**: Amazon CloudWatch Logs/Alarms.

---

## 2. Step-by-Step AWS Deployment Process

### Step 1: Provision Amazon RDS (PostgreSQL 16 + `pgvector`)
1. Create an RDS PostgreSQL 16 instance inside private VPC subnets.
2. Connect via bastion/SSM and initialize the schema:
   ```bash
   psql "$DATABASE_URL" -f packages/database/migrations/001_initial_pgvector_schema.sql
   psql "$DATABASE_URL" -f packages/database/migrations/002_paper_reviews.sql
   psql "$DATABASE_URL" -f packages/database/migrations/003_questionnaire_reviews.sql
   psql "$DATABASE_URL" -f packages/database/migrations/004_editor_decisions.sql
   ```
3. Store `DATABASE_URL` in **AWS Secrets Manager**.

### Step 2: Create S3 Buckets & Verify SES Sender
1. Create S3 buckets:
   - `raly-papers-<env>` (block public access, SSE-KMS enabled) for raw/processed papers and `.pdf` reports.
   - `raly-web-<env>` for static React Web assets.
2. In **Amazon SES**, verify your editorial sender domain or email (e.g. `editorial@yourdomain.com`) and request production access.

### Step 3: Build & Push Backend Docker Image to Amazon ECR
```bash
aws ecr create-repository --repository-name raly-api --region us-east-1
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com

docker build -f apps/api/Dockerfile -t raly-api:latest .
docker tag raly-api:latest <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com/raly-api:latest
docker push <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com/raly-api:latest
```

### Step 4: Deploy FastAPI on Amazon ECS (Fargate)
1. Create an ECS Cluster and Task Definition pointing to the ECR image (`port 8000`, health check `/health`).
2. Inject environment variables / Secrets Manager references:
   - `DATABASE_URL` (from Secrets Manager)
   - `EMAIL_PROVIDER=ses`
   - `AWS_REGION=us-east-1`
   - `SES_FROM_EMAIL=editorial@yourdomain.com`
3. Attach an Application Load Balancer (HTTPS via ACM certificate) and point `api.yourdomain.com` in Route 53.

### Step 5: Deploy React Web Frontend to S3 + CloudFront
```bash
cd apps/web
VITE_API_URL=https://api.yourdomain.com npm run build
aws s3 sync dist/ s3://raly-web-<env>/ --delete
```
Create a CloudFront distribution in front of `raly-web-<env>` with SPA fallback (`403/404 -> /index.html`) and attach `app.yourdomain.com`.

### Step 6: Configure Mobile App (`apps/mobile`) for Production API
Point `apps/mobile/src/services/api.ts` (or user settings) to `https://api.yourdomain.com` and build release artifacts via EAS (`eas build -p android --profile production` and `eas build -p ios --profile production`).

---

## 3. Standard Formats Provided to Clients (Journals, Conferences & Integrations)

To integrate seamlessly with OJS, OpenReview, Editorial Manager, or custom client portals, Raly exposes:

| Use Case | Format | Endpoint / Mechanism |
| :--- | :--- | :--- |
| **API Contract & SDK Generation** | **OpenAPI 3.1.0** (`application/json` / YAML) | `/openapi.json`, `/docs`, and `packages/contracts/openapi.yaml` |
| **Paper Intake (Client Upload)** | **`.pdf`, `.docx`, `.doc`, `.rtf`, `.md`, `.txt`, `.tex`, `.html`** | `POST /api/v1/reviews/analyze-document` (`multipart/form-data`) |
| **Machine-Readable Review & Scores** | **JSON** (`RalyReview` schema) | `GET /api/v1/reviews/{review_id}` |
| **Downloadable Formal Report** | **PDF** (`application/pdf`) | `GET /api/v1/reviews/{review_id}/report.pdf` |
| **Editorial Decision & Author Notification** | **JSON + Email (SMTP / AWS SES)** | `POST /api/v1/reviews/{review_id}/decision` |
| **Paper Metadata Exchange** | **JSON** (`RalyPaper` / Crossref-compatible fields) | `GET /api/v1/papers`, `POST /api/v1/papers/ingest/doi` |
| **Semantic Corpus Retrieval** | **JSON** (ranked chunks + page + score) | `POST /api/v1/search/semantic` |
