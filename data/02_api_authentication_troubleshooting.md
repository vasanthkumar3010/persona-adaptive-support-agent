# API Authentication Troubleshooting

## Section: Authentication Overview
Our API uses OAuth 2.0 client credentials flow for server-to-server authentication. Clients must request an access token from the /oauth/token endpoint using their client_id and client_secret. Access tokens are valid for 3600 seconds (1 hour) and must be refreshed before expiry.

## Section: Common Error - 401 Unauthorized
A 401 Unauthorized response typically means the access token is missing, malformed, or expired. Verify that the Authorization header is formatted exactly as "Bearer <token>" with a single space after "Bearer". Tokens expired for more than 60 seconds will always be rejected; there is no grace period.

## Section: Common Error - invalid_client
An "invalid_client" error during token generation means the client_id or client_secret is incorrect, or the client has been disabled in the developer dashboard. Regenerating the client_secret invalidates the previous secret immediately and requires updating all integrations that use it.

## Section: Rate Limiting and 429 Errors
The API enforces a rate limit of 100 requests per minute per API key on the Standard plan and 1000 requests per minute on the Enterprise plan. Exceeding this returns HTTP 429 with a Retry-After header indicating the number of seconds to wait. Clients should implement exponential backoff rather than retrying immediately.

## Section: Webhook Signature Verification Failures
Webhook payloads are signed using HMAC-SHA256 with your webhook signing secret. Signature verification failures are almost always caused by verifying against the raw request body after it has been modified by JSON parsing middleware. Always verify the signature against the exact raw bytes received before any parsing.

## Section: Logs and Debugging
Detailed API request logs, including request IDs, are available in the developer dashboard under Logs > API Requests, retained for 30 days. When reporting an authentication issue, always include the X-Request-Id header value from the failed response so it can be traced server-side.
