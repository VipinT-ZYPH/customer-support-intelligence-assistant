# AWS Deployment Plan (Proposal Only — Approval Required)

> **Status:** Planning document only. No AWS resources have been provisioned.

## 1. Recommended Target Architecture

- **API Service:** **AWS ECS on Fargate** running the containerized FastAPI application (`Dockerfile`).
- **Vector Storage Persistence:** **Amazon EFS** mounted at `/app/chroma_db` so ChromaDB persists across container restarts and deployments.
- **Knowledge Base Source Files:** **Amazon S3** bucket synced into the container or via an ingestion job.
- **LLM Hosting Options:**
  - *Option A (Self-hosted Mistral 7B):* **EC2 `g5.xlarge`** (1× NVIDIA A10G 24 GB VRAM) running Ollama inside a private VPC subnet.
  - *Option B (Managed Serverless):* **Amazon Bedrock** (e.g., Mistral 7B Instruct) using the modular `LLMProvider` abstraction—no GPU EC2 management required.
- **Networking & Edge:** Application Load Balancer (HTTPS via ACM) in front of ECS Fargate tasks in private subnets, with AWS Secrets Manager for configuration.
- **Observability:** Amazon CloudWatch Logs, container insights, and `/health` target group checks.

## 2. Rough Monthly Cost Considerations (Estimates, Not Quotes)

| Component | Configuration | Est. Order of Magnitude |
| :--- | :--- | :--- |
| ECS Fargate (API) | 1 vCPU, 4 GB RAM (24/7) | ~$35–$50/month |
| Amazon EFS | <5 GB ChromaDB | ~$2–$5/month |
| Application Load Balancer | Low traffic | ~$18–$25/month |
| Amazon Bedrock (Option B) | Light dev/demo token volume | Usage-based (~$5–$30/month) |
| EC2 `g5.xlarge` (Option A) | On-demand 24/7 (if self-hosting) | ~$730+/month (stop when idle to save heavily) |

## 3. Security Considerations

- Store API keys and environment secrets in **AWS Secrets Manager** (never baked into Docker images).
- Run ECS tasks and Ollama/EC2 inside **private subnets** with strict Security Group rules (only port `11434` reachable from the API SG).
- Enforce HTTPS/TLS at the ALB using ACM certificates.
- Use least-privilege IAM task execution roles (read-only S3 access for knowledge base sync).
- Enable S3 encryption at rest (SSE-S3/KMS) and block public bucket access.
