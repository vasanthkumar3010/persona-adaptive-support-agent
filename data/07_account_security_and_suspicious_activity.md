# Account Security and Suspicious Activity

## Section: Detecting Suspicious Login Activity
Our system flags logins from new devices or unusual geographic locations and sends an email alert. If you did not initiate the login, change your password immediately and review the "Active Sessions" list under Settings > Security, where you can revoke any session remotely.

## Section: Compromised Account Procedure
If an account is suspected of being compromised (unauthorized changes to billing details, email, or 2FA settings), it must be escalated to the security team immediately. Standard support cannot lift account restrictions placed automatically during a suspected compromise; only the security team can verify identity and restore access.

## Section: Enabling Two-Factor Authentication
2FA can be enabled under Settings > Security > Two-Factor Authentication, supporting both authenticator apps (TOTP) and SMS. We recommend authenticator apps over SMS due to SIM-swapping risks. Enterprise accounts can enforce mandatory 2FA for all users in the organization.

## Section: Single Sign-On (SSO)
SSO via SAML 2.0 is available on the Enterprise plan. Once SSO is enforced for a domain, users on that domain can no longer log in with a standalone password; all password reset requests for SSO-enforced domains must be redirected to the organization's identity provider.
