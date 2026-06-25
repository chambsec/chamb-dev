# infra/deploy.ps1
# Usage: .\infra\deploy.ps1  (run from project root)
# Builds the React app and deploys to S3 bucket root + invalidates chamb.dev /command/*
# NOTE: Files go to bucket ROOT (not /command/) because the LIVE cc-spa-router
# CloudFront function strips the /command prefix before S3 origin lookup.

$ErrorActionPreference = 'Stop'

$bucket = 'cc-chamb-dev-260492119410'
$distId = 'E15STNEPORHNJV'

Write-Host "Building..."
npm run build

Write-Host "Syncing to s3://$bucket/ ..."
aws s3 sync dist/ "s3://$bucket/" --delete --region us-east-1 --profile dbd60

Write-Host "Invalidating CloudFront $distId /* ..."
aws cloudfront create-invalidation `
  --distribution-id $distId `
  --paths "/*" `
  --region us-east-1 `
  --query 'Invalidation.[Id,Status]' `
  --output text `
  --profile dbd60

Write-Host "Deploy complete."
