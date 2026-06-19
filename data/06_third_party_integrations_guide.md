# Third-Party Integrations Guide

## Section: Supported Integrations
We natively support integrations with Slack, Salesforce, Google Workspace, Microsoft Teams, and Zapier. Each integration is configured under Settings > Integrations and requires OAuth consent from an account administrator.

## Section: Slack Integration Issues
If Slack notifications stop arriving, the most common cause is the Slack app token being revoked when the connecting user's Slack account was deactivated. Reconnect the integration using an active Slack admin account. Channel-specific notification failures are usually due to the bot not being invited to that channel; use "/invite @OurAppBot" in the target channel.

## Section: Zapier Integration Limits
Zapier integrations are subject to the rate limits of the underlying API (see API documentation) and additionally to Zapier's own plan-based task limits. "Task failed" errors in Zapier's history are almost always due to the Zapier plan running out of monthly tasks, not an issue with our platform.

## Section: Salesforce Sync Conflicts
When syncing with Salesforce, field-level conflicts are resolved using a "most recently updated wins" strategy by default. Customers needing custom conflict resolution rules must use the Enterprise plan's advanced sync configuration.
