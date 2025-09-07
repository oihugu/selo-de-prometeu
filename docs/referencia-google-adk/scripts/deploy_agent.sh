#!/bin/bash

# --- deploy_agent.sh ---
# Deploys a specified ADK agent to Google Cloud Run using `adk deploy`.
#
# This script automates the process of calling `adk deploy cloud_run`,
# setting a conventional service name, and including the ADK test UI.
#
# Pre-requisites:
#   1. Google Cloud SDK (`gcloud`) is installed and authenticated (`gcloud auth login`).
#   2. The `adk` CLI is installed.
#   3. Environment variables `GOOGLE_CLOUD_PROJECT` and `GOOGLE_CLOUD_LOCATION` are set.
#
# Usage:
#   ./scripts/deploy_agent.sh <agent_folder_name>
#
# Example:
#   export GOOGLE_CLOUD_PROJECT="your-project-id"
#   export GOOGLE_CLOUD_LOCATION="us-central1"
#   ./scripts/deploy_agent.sh elevenlabs_agent

# --- Configuration & Validation ---

# Exit immediately if a command exits with a non-zero status.
set -e

# Source environment variables from .env file if it exists
if [ -f ./.env ]; then
  echo "✅ Found .env file, sourcing variables..."
  set -a # Automatically export all variables
  source ./.env
  set +a # Stop automatically exporting
else
  echo "ℹ️  No .env file found. Relying on environment variables being pre-exported."
fi

# Check if an agent folder name was provided as the first argument.
if [ -z "$1" ]; then
  echo "❌ Error: No agent folder name provided."
  echo "Usage: $0 <agent_folder_name>"
  exit 1
fi

AGENT_FOLDER_NAME=$1
# Sanitize the folder name to remove any trailing slashes, which are invalid in service names.
AGENT_FOLDER_NAME=${AGENT_FOLDER_NAME%/}
AGENT_PATH="./${AGENT_FOLDER_NAME}"

# Check if the required environment variables are set.
if [ -z "$GOOGLE_CLOUD_PROJECT" ]; then
  echo "❌ Error: GOOGLE_CLOUD_PROJECT environment variable is not set."
  echo "Please set it before running the script:"
  echo "export GOOGLE_CLOUD_PROJECT=\"your-gcp-project-id\""
  exit 1
fi

if [ -z "$GOOGLE_CLOUD_LOCATION" ]; then
  echo "❌ Error: GOOGLE_CLOUD_LOCATION environment variable is not set."
  echo "Please set it before running the script:"
  echo "export GOOGLE_CLOUD_LOCATION=\"your-chosen-region\""
  exit 1
fi

# Check if the agent directory exists.
if [ ! -d "$AGENT_PATH" ]; then
  echo "❌ Error: Agent directory not found at ${AGENT_PATH}"
  exit 1
fi

# --- Deployment ---

# Sanitize the agent name for use in the Cloud Run service name.
# Replace underscores with dashes, as underscores are not allowed by Cloud Run.
SANITIZED_AGENT_NAME=${AGENT_FOLDER_NAME//_/-}

# Define a service name based on the agent folder name for consistency.
SERVICE_NAME="${SANITIZED_AGENT_NAME}-adk-service"

echo "--------------------------------------------------"
echo "🚀 Deploying Agent: ${AGENT_FOLDER_NAME}"
echo "   Project: ${GOOGLE_CLOUD_PROJECT}"
echo "   Region: ${GOOGLE_CLOUD_LOCATION}"
echo "   Service Name: ${SERVICE_NAME}"
echo "   Source Path: ${AGENT_PATH}"
echo "--------------------------------------------------"

echo ""
echo "ℹ️  The deployment process has started and can take several minutes."
echo "   You can monitor the live status in the Google Cloud Console:"
echo "   - Cloud Build (Container building): https://console.cloud.google.com/cloud-build/builds?project=${GOOGLE_CLOUD_PROJECT}"
echo "   - Cloud Run (Service deployment):   https://console.cloud.google.com/run?project=${GOOGLE_CLOUD_PROJECT}"
echo ""
echo "Waiting for deployment to complete..."
echo ""

# Create a temporary file to store the deployment logs.
LOG_FILE=$(mktemp)

# Ensure the log file is cleaned up when the script exits, for any reason.
trap 'rm -f "$LOG_FILE"' EXIT

# Run the deployment command, teeing output to the log file and stdout.
# This allows the user to see prompts and interact with the command, while
# still capturing the output for failure analysis.
adk deploy cloud_run \
  --project "$GOOGLE_CLOUD_PROJECT" \
  --region "$GOOGLE_CLOUD_LOCATION" \
  --service_name "$SERVICE_NAME" \
  --with_ui \
  "$AGENT_PATH" 2>&1 | tee "$LOG_FILE"

# PIPESTATUS is a bash array holding the exit codes of commands in a pipeline.
# We check the status of the first command (`adk deploy`).
ADK_STATUS=${PIPESTATUS[0]}

# Check if the command failed based on its exit status or by grepping the log
# for the specific failure string, which is what the original script did.
if [ "$ADK_STATUS" -ne 0 ] || grep -q "Deploy failed" "$LOG_FILE"; then
  echo ""
  echo "❌ Deployment terminated with a failure. Please review the logs above."
  exit 1
else
  echo ""
  echo "✅ Deployment of '${AGENT_FOLDER_NAME}' completed."
  echo "   Find your service URL in the logs above."
  echo ""
  echo "➡️  IMPORTANT: After deployment, you must manually add any required API keys"
  echo "   (e.g., ANTHROPIC_API_KEY, ELEVENLABS_API_KEY) as environment variables"
  echo "   to the new revision in the Google Cloud Console."
fi 