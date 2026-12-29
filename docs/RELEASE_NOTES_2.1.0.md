# RoadLens v2.1.0 draft

Publication is pending a supported Pillow fix, a clean dependency audit, and passing release verification. See the [security release gate](SECURITY.md).

## Changes

- Grounded AI Assistant, optional server-side providers, and offline analysis.
- Separate Great Britain severity research with prediction serving disabled.
- Loopback Docker defaults, production readiness checks, structured request logs, bounded request bodies, and administrative write quotas.
- Smaller static transfers with HTTP compression and one model registry read per Overview request.
- Verified SQLite restoration and preservation of uploaded CSV files across container replacement.

The previous-year baseline remains the preferred forecast. See the [deployment guide](DEPLOYMENT.md) for measured results and hosting limits.

## Publication checks

Verify Ubuntu and Windows Actions, review the exact release commit, and check the offline ZIP contents and checksum. Merge through a pull request after the security gate clears, verify main CI, and then attach verified assets to the release. A public URL belongs in the release notes only after the hosted application passes smoke and security checks.
