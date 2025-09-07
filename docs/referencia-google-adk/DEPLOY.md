# Deploying Single ADK Agents to Google Cloud Run

This document outlines two primary methods for deploying a single ADK agent to Google Cloud Run.

1.  **Simple Deployment (`adk deploy`)**: Best for basic agents with no external Python dependencies.
2.  **Robust Deployment (`gcloud`)**: The recommended method for any agent that has dependencies in `requirements.txt` or requires a custom build environment.

---

## Method 1: The Simple Path with `adk deploy`

This method uses the `scripts/deploy_agent.sh` helper script, which is a thin wrapper around the `adk deploy cloud_run` command. It's the fastest way to get a simple agent running on the web for direct interaction via the ADK Web UI.

### How to Use

1.  **Set Environment Variables**: Create a `.env` file in the project root or export these variables in your shell:
    ```bash
    # .env file
    GOOGLE_CLOUD_PROJECT="your-gcp-project-id"
    GOOGLE_CLOUD_LOCATION="us-central1"
    ```
2.  **Run the script**: Execute the script with the folder name of the agent you want to deploy.
    ```bash
    ./scripts/deploy_agent.sh reddit_agent
    ```

### Key Limitations & Issues

This simplified deployment method has several common pitfalls because it auto-generates a minimal `Dockerfile` and has limited configuration options.

#### Issue 1: Ignored Dependencies

- **Cause**: The `adk deploy` command **does not** install packages from your project's `requirements.txt` file. The auto-generated container is very basic.
- **Impact**: If your agent relies on any third-party library (e.g., for its tools), the deployment will fail. For example, an agent using a remote MCP toolset might need the `uv` or `git` package to be installed, but `adk deploy` will not include them.
- **Solution**: You must switch to **Method 2** to use a custom `Dockerfile` that installs your dependencies.

#### Issue 2: `The request was not authenticated`

- **Cause**: By default, `adk deploy` creates a **private** service that requires authentication. When you visit the service URL in a browser, the request is blocked.
- **Solution (for quick testing)**:
  1.  In the Google Cloud Console, navigate to **Cloud Run**.
  2.  Click on your newly deployed service (e.g., `reddit-agent-adk-service`).
  3.  Go to the **"Security"** tab.
  4.  Select **"Allow unauthenticated invocations"** and save. You will now be able to access the ADK Web UI.

> **Conclusion**: Use this method for quick tests of simple agents. For any agent with dependencies, you must use Method 2.

---

## Method 2: The Robust Path with `gcloud` (Recommended)

This method uses our powerful `scripts/deploy_agent_gcloud.sh` script to securely deploy agents with dependencies. It's the recommended path for any agent that isn't just a basic demo.

### Three-Step Deployment Process

Here is the simple, end-to-end process for deploying an agent.

**Step 1: Store Your Secrets (One-Time Setup per Secret)**

For any sensitive value like an API key, you must store it in Google Secret Manager. **Do not put secrets in `.env` files for cloud deployment.**

1.  Go to the **Secret Manager** page in the Google Cloud Console.
2.  Click **"Create Secret"**.
3.  Give it a name (e.g., `NOTION_API_KEY`) and enter the secret value.

**Step 2: Deploy the Agent's Code**

Run our helper script from your terminal. This builds your agent's container and deploys it to Cloud Run.

```bash
./scripts/deploy_agent_gcloud.sh your_agent_name
```

_The script will automatically use your root `.env` file for deployment variables like `GOOGLE_CLOUD_PROJECT`._

**Step 3: Connect Secrets & Grant Permissions (First Deployment Only)**

After the script finishes, you must grant your new service permission to access secrets, and then tell it which secrets to use.

1.  **Grant Permissions:**

    - First, find your agent's ID card. Go to the **Cloud Run** page, click your new service, and find the **Service Account** email on the main page (it ends in `@developer.gserviceaccount.com`). Copy it.
    - Now go to **Secret Manager**. For each secret your agent needs:
      - Click the secret name.
      - In the **Permissions** panel on the right, click **Grant Access**.
        - _Note: You might already see your service account listed with an inherited role like "Editor". This is normal. You cannot edit this inherited role. You must still click **Grant Access** to add the new, specific `Secret Manager Secret Accessor` role._
      - Paste the service account email as the **"New principal"**.
      - Assign the role **`Secret Manager Secret Accessor`**.
      - Click **Save**.

2.  **Connect the Secrets:**
    - Go back to your service in **Cloud Run** and click **"Edit and deploy new revision"**.
    - Go to the **"Variables & Secrets"** tab.
    - Under **"Environment variables"**, click **"Add Variable"**.
    - Enter the name your code expects (e.g., `NOTION_API_KEY`).
    - For the value, select the **"Reference a secret"** option.
    - Choose your secret from the dropdown and select the `latest` version. Repeat for all secrets.
    - Click **"Deploy"**.

Your agent is now securely deployed. Its secret keys are injected at runtime by Cloud Run and are never stored in the container image.

---

### Technical Details & Reference

The following sections provide more detail on how the deployment process works for reference.

#### The `Dockerfile.template`

This file is the key to customizing the build. It serves as a template for the `Dockerfile` that will be used to build your agent's container image.

Here is a recommended `Dockerfile.template` for a single agent:

```dockerfile
# Dockerfile.template - A template for building a single ADK agent

# Use an official Python runtime as a parent image
FROM python:3.11-slim

# Set the working directory in the container
WORKDIR /app

# Copy and install dependencies from requirements.txt
# This is the key step missing from `adk deploy`
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# The deploy script stages the agent code into an `agents` directory.
# Copy the staged agent code into the container.
COPY ./agents ./agents

# This command, executed by the deploy script, creates the __init__.py file
# that makes the 'agents' directory a Python package. This is required for
# the ADK discovery mechanism.
# RUN touch ./agents/__init__.py

# Set GOOGLE_GENAI_USE_VERTEXAI=1 for secure authentication on Cloud Run
ENV GOOGLE_GENAI_USE_VERTEXAI=1

# Cloud Run provides a PORT env var that our container must listen on.
# The ADK web server will automatically use this port.
ENV PORT 8080

# The command `adk web` discovers and runs agents.
# We point it to the specific agent package to run.
# The __AGENT_DIR__ placeholder is replaced by the script.
CMD ["adk", "web", "agents.__AGENT_DIR__"]
```

#### Understanding `GOOGLE_GENAI_USE_VERTEXAI`

This setting in your `Dockerfile.template` is a critical switch that tells your agent how to talk to Google's AI models.

- **`GOOGLE_GENAI_USE_VERTEXAI=0` (The Public Door)**

  - **How it works:** Requires a `GOOGLE_API_KEY` to authenticate.
  - **When to use:** Perfect for **local development**. Your local machine is outside Google's cloud and needs an API key to prove it has access.

- **`GOOGLE_GENAI_USE_VERTEXAI=1` (The Employee Door)**
  - **How it works:** Uses the agent's native Cloud Run identity to authenticate. No API key is needed.
  - **When to use:** This is the **best and most secure practice for cloud deployments**.
  - **One-Time Setup:** You must enable the `Vertex AI API` on your Google Cloud project for this to work. Run this command once per project: `gcloud services enable aiplatform.googleapis.com --project=your-gcp-project-id`.
