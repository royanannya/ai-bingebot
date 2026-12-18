#!/usr/bin/env bash
# Publish frontend/ to AWS Amplify Hosting (manual zip deploy) and print the URL.
# Needs infra/outputs.json from: cd infra && cdk deploy --outputs-file outputs.json
# Needs AWS CLI v2 (check: aws --version).
set -euo pipefail
cd "$(dirname "$0")/.."

API_URL=$(python3 -c "import json;print(json.load(open('infra/outputs.json'))['BingeBotStack']['ApiUrl'])")
echo "window.BINGEBOT_API = \"$API_URL\";" > frontend/config.js

APP_ID=$(cat .amplify_app_id 2>/dev/null || true)
if [ -z "$APP_ID" ]; then
  APP_ID=$(aws amplify create-app --name bingebot --query app.appId --output text)
  aws amplify create-branch --app-id "$APP_ID" --branch-name main >/dev/null
  echo "$APP_ID" > .amplify_app_id
fi

rm -f frontend.zip
(cd frontend && zip -qr ../frontend.zip index.html dashboard.html config.js)
read -r JOB_ID UPLOAD_URL < <(aws amplify create-deployment --app-id "$APP_ID" --branch-name main \
  --query '[jobId,zipUploadUrl]' --output text)
curl -sS -T frontend.zip "$UPLOAD_URL" >/dev/null
aws amplify start-deployment --app-id "$APP_ID" --branch-name main --job-id "$JOB_ID" >/dev/null

URL="https://main.${APP_ID}.amplifyapp.com"
echo "Deploying. Site: $URL"
echo "$URL" > .site_url
echo "QR code: python3 scripts/make_qr.py"
