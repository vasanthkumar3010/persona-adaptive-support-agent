# Data Import and Export Guide

## Section: Exporting Your Data
You can export all account data in CSV or JSON format from Settings > Data > Export. Exports are generated asynchronously and you will receive an email with a download link once ready, typically within 10 minutes for accounts under 100,000 records. Larger accounts may take up to 24 hours.

## Section: CSV Import Format Requirements
CSV imports must use UTF-8 encoding with a header row. Required columns are "name", "email", and "status". Date fields must follow ISO 8601 format (YYYY-MM-DD). Files larger than 50MB must be split into multiple files before import.

## Section: Common Import Errors
"Row X: invalid email format" means the email column failed regex validation; check for missing @ symbols or trailing spaces. "Duplicate key violation" means a record with the same unique identifier already exists; use the "update existing" import mode instead of "create new" to resolve this.

## Section: Data Retention After Account Cancellation
After an account is cancelled, data is retained for 90 days in case of reactivation, after which it is permanently deleted and cannot be recovered. Export your data before cancelling if you wish to keep a copy.
