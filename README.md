# Google Cloud License Distribution Tool

A lightweight CLI tool for distributing and retracting Gemini Enterprise licenses across Google Cloud projects.

## Features

- **Global & Regional Support**: Manage distributions for `global`, `us`, and `eu` locations.
- **License Aggregation**: Automatically updates existing license configurations instead of creating redundant ones.
- **Searchable Projects**: Easily find target projects by name or ID using `gcloud`'s server-side filtering.
- **Project ID Resolution**: Automatically resolves numeric Project Numbers back to user-friendly Project IDs.
- **Zero Dependencies**: Runs in any Google Cloud Shell environment using only the Python standard library and pre-installed `gcloud`/`curl` binaries.
- **Real-time Status**: Shows "Total," "Distributed," and "Available" counts for your subscriptions.

## Prerequisites

1.  **Google Cloud SDK**: `gcloud` must be installed and initialized.
2.  **ADC Login**: Run the following command to authenticate:
    ```bash
    gcloud auth application-default login
    ```
3.  **Quota Project**: Ensure a quota project is set in your config:
    ```bash
    gcloud config set project <YOUR_PROJECT_ID>
    ```

## Usage

1.  **Run the script**:
    ```bash
    python license_manager.py
    ```
2.  **Select a Billing Account**: Choose from the list of billing accounts you have access to.
3.  **Select a Subscription**: Choose an active Gemini Enterprise subscription.
4.  **Manage Licenses**:
    -   **Distribute**: Select a target project and location, then specify the number of licenses to add.
    -   **Retract**: View active distributions and pull licenses back to the billing account.

## Important Notes

- **Retraction Limit**: The Gemini Enterprise API restricts license retraction to **once per PST day** per project configuration.
- **Location Sync**: Distribution and Retraction actions must use the regional endpoint that matches the project's license configuration location.

## Security

This tool uses Application Default Credentials (ADC). It never stores or logs your API keys or sensitive tokens.
