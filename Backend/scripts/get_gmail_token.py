#!/usr/bin/env python3
"""
Script to obtain Gmail OAuth tokens for the ticketing system.
Run this script to generate a refresh token for Gmail integration.
"""
from google_auth_oauthlib.flow import InstalledAppFlow
import json
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Step 1: Define the scope you need
SCOPES = ["https://mail.google.com/"]  # Full Gmail access

# Step 2: Get credentials from environment variables
client_id = os.getenv("GMAIL_CLIENT_ID")
client_secret = os.getenv("GMAIL_CLIENT_SECRET")

if not client_id or not client_secret:
    print("Error: GMAIL_CLIENT_ID or GMAIL_CLIENT_SECRET not found in .env file")
    exit(1)

# Step 3: OAuth 2.0 flow
flow = InstalledAppFlow.from_client_config(
    {
        "installed": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost", "urn:ietf:wg:oauth:2.0:oob"]
        }
    },
    SCOPES,
)

# Step 4: Run local server to complete OAuth consent
print("Starting OAuth flow. A browser window will open for you to authorize the application.")
creds = flow.run_local_server(port=0)

# Step 5: Print tokens
print("\nAccess Token:", creds.token)
print("\nRefresh Token:", creds.refresh_token)
print("\nToken Expiry:", creds.expiry)

# Step 6: Save tokens to file
token_file_path = os.path.join(os.path.dirname(__file__), "..", "gmail_token.json")
with open(token_file_path, "w") as token_file:
    json.dump({
        "access_token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_expiry": creds.expiry.isoformat()
    }, token_file, indent=4)

print(f"\nTokens saved to {token_file_path}")
print("\nIMPORTANT: Add the refresh token to your .env file as GMAIL_REFRESH_TOKEN")