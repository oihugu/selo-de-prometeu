#!/bin/bash

# --- deploy_agent_gcloud.sh ---
# Deploys a specific ADK agent to Google Cloud Run by creating a temporary,
# clean source directory for the build.
#
# This script mimics the behavior of `adk deploy` by:
# 1. Creating a temporary staging directory.
# 2. Copying ONLY the specified agent's code and requirements.txt into it.
# 3. Generating a Dockerfile inside the staging directory.
# 4. Pointing `gcloud run deploy --source` to this clean source directory.
# This ensures that only the necessary files are uploaded to Google Cloud.
#
# Pre-requisites:
#   1. Google Cloud SDK (`gcloud`) is installed and authenticated.
#   2. A `Dockerfile.template` file exists in the project root.
#
# Usage:
#   ./scripts/deploy_agent_gcloud.sh <agent_directory_name>
#
# Example:
#   ./scripts/deploy_agent_gcloud.sh reddit_agent

# --- Configuration & Validation ---
set -e

if [ -z "$1" ]; then
  echo "❌ Error: Missing agent directory name."
  echo "Usage: ./scripts/deploy_agent_gcloud.sh <agent_directory_name>"
  exit 1
fi

AGENT_DIR=$1
SERVICE_NAME=$(echo "${AGENT_DIR}" | tr '[:upper:]' '[:lower:]' | sed 's/_/-/g')-service

# Create a secure temporary directory for our clean source
TMP_DIR=$(mktemp -d -t adk-deploy-XXXXXX)
echo "🔧 Created temporary staging directory at: ${TMP_DIR}"

# Ensure the temporary directory is removed on script exit
trap 'echo "🧹 Cleaning up temporary directory..."; rm -rf "$TMP_DIR"' EXIT

# Source environment variables from .env file if it exists
if [ -f ./.env ]; then
  echo "✅ Found .env file, sourcing variables..."
  set -a
  source ./.env
  set +a
else
  echo "ℹ️  No .env file found. Relying on pre-exported variables."
fi

if [ -z "$GOOGLE_CLOUD_PROJECT" ] || [ -z "$GOOGLE_CLOUD_LOCATION" ]; then
  echo "❌ Error: GOOGLE_CLOUD_PROJECT and/or GOOGLE_CLOUD_LOCATION are not set."
  exit 1
fi

# --- Staging Area Preparation ---
echo "📦 Preparing clean source directory for deployment..."

# 1. Copy required files to the temp directory
mkdir -p "${TMP_DIR}/agents"
cp -r "${AGENT_DIR}" "${TMP_DIR}/agents/"
cp "requirements.txt" "${TMP_DIR}/"
touch "${TMP_DIR}/agents/__init__.py"

# Copy the agent-specific .env file if it exists.
# IMPORTANT: For cloud deployments, this file should NOT contain secrets.
# Use it for non-sensitive, agent-specific configuration only.
AGENT_ENV_FILE="${AGENT_DIR}/.env"
if [ -f "$AGENT_ENV_FILE" ]; then
  echo "✅ Found agent-specific .env file, copying to staging directory..."
  cp "$AGENT_ENV_FILE" "${TMP_DIR}/agents/${AGENT_DIR}/"
else
  echo "ℹ️  No agent-specific .env file found at '${AGENT_ENV_FILE}'. This is safe to ignore."
fi

# 2. Generate the Dockerfile inside the temp directory from the template
sed "s|__AGENT_DIR__|${AGENT_DIR}|g" "Dockerfile.template" > "${TMP_DIR}/Dockerfile"

echo "   Staging directory contents:"
ls -lR "$TMP_DIR"
echo ""

# --- Deployment ---
echo "🚀 Deploying agent: ${AGENT_DIR} from clean source directory"
echo "   Project:      ${GOOGLE_CLOUD_PROJECT}"
echo "   Region:       ${GOOGLE_CLOUD_LOCATION}"
echo "   Service Name: ${SERVICE_NAME}"
echo "--------------------------------------------------"
echo "ℹ️  You can monitor the live status in the Google Cloud Console:"
echo "   - Cloud Build: https://console.cloud.google.com/cloud-build/builds?project=${GOOGLE_CLOUD_PROJECT}"
echo "   - Cloud Run:   https://console.cloud.google.com/run?project=${GOOGLE_CLOUD_PROJECT}"
echo "Waiting for deployment to complete..."
echo ""

# 3. Run the gcloud deploy command pointing to the temporary directory
gcloud run deploy "$SERVICE_NAME" \
  --source "$TMP_DIR" \
  --region "$GOOGLE_CLOUD_LOCATION" \
  --project "$GOOGLE_CLOUD_PROJECT" \
  --port=8080 \
  --memory=1Gi \
  --allow-unauthenticated

echo ""
echo "✅ Deployment of service '${SERVICE_NAME}' for agent '${AGENT_DIR}' complete."
echo "➡️  IMPORTANT: Remember to add any required API keys"
echo "   as environment variables in the Google Cloud Console for the new service." 