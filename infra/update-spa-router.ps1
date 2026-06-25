$ErrorActionPreference = 'Stop'

Write-Host "Getting ETag..."
$etag = aws cloudfront describe-function --name cc-spa-router --profile dbd60 --query ETag --output text
Write-Host "ETag: $etag"

Write-Host "Updating function..."
$result = aws cloudfront update-function `
  --name cc-spa-router `
  --if-match $etag `
  --function-config '{"Comment":"SPA router for /command/* — rewrites non-asset paths to index.html","Runtime":"cloudfront-js-2.0"}' `
  --function-code "fileb://C:/projects/cc-command-center/infra/cc-spa-router.js" `
  --profile dbd60 | ConvertFrom-Json
$newEtag = $result.ETag
Write-Host "Update ETag: $newEtag"

Write-Host "Publishing function..."
aws cloudfront publish-function --name cc-spa-router --if-match $newEtag --profile dbd60
Write-Host "DONE - cc-spa-router published"
