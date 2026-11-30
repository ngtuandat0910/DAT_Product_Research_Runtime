# DAT Product Knowledge Base 2.3

This public catalog stores only authorized public metadata and reviewed technical facts with source locators. Initial catalog is empty. No customer files, internal pricing, confidential documents, credentials, proprietary assets, or manufacturer PDF copies without redistribution rights.

- `catalog.json`: canonical data register; increment catalog_revision for reviewed changes.
- `catalog-schema.json`: structural contract; exact manufacturer, series, SKU, scope, revision/firmware context, region, field and operating conditions.
- Review: inspect the actual manufacturer document, revision, table/printed/PDF page, unit and conditions. Source hash when bytes available. REVIEWED is a historical review status, not live verification. CONFLICT and SUPERSEDED are never accepted as verified input.
- Retrieve exact model; do not merge similarly named families, region variants or firmware. A series-level fact never automatically applies to a SKU. Refresh source before critical use; lack of records is not proof of lack of support. Preserve conflicting facts and provenance, do not silently overwrite.
- Pin Git commit SHA when available; record catalog revision and actual retrieval result. Use read-only GitHub access in research. Changes require explicit authorization, source review and review of public-disclosure permissions. Use a reviewed change proposal, not automatic write-back.
