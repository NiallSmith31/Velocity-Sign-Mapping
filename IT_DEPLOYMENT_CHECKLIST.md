# Velocity IT — hosting and access request

## Requested outcome
Approve a private internal web application for authorised Velocity supervisors to process sign-placement records and generate maps and coordinate exports.

## Proposed platform
- Azure App Service (or approved Azure container hosting)
- Microsoft Entra ID authentication
- Azure Key Vault for the What3Words API key
- Azure Storage for temporary/generated files, with an agreed retention period
- HTTPS only; restricted access to authorised company identities
- Application Insights / audit logging, subject to company policy

## Decisions required from IT
1. Approved Azure subscription, resource group and hosting region.
2. Whether Entra app registration can be created and who owns it.
3. Authentication policy: company tenant only, MFA, supervisor group.
4. Data classification and whether uploaded worksite/client data may be processed.
5. Storage retention/deletion policy and backup requirements.
6. Outbound network access to the What3Words API and map tile provider.
7. Approved map provider/licensing and whether Google Maps is required specifically.
8. Security review, vulnerability scanning and deployment process.
9. Named application owner and support contact.

## API key handling
The What3Words API key must be held in Azure Key Vault or an equivalent approved secrets manager. It must never be stored in the browser, uploaded spreadsheets, source code or user-visible logs.

## Pilot
Use synthetic or anonymised sample files first. Do not use live operational data until IT has approved the service.
