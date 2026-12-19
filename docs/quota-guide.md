# YouTube Data API Quota Notes

This document is a provider reference, not a claim that Social Bridge currently manages YouTube quota or exposes quota-monitoring commands.

YouTube Data API quota costs and default allocations are controlled by Google and can change. Consult the official documentation before relying on any number:

- [YouTube Data API quota costs](https://developers.google.com/youtube/v3/determine_quota_cost)
- [YouTube Data API quota and compliance audits](https://developers.google.com/youtube/v3/guides/quota_and_compliance_audits)
- [YouTube API Services Terms](https://developers.google.com/youtube/terms/api-services-terms-of-service)

Social Bridge must surface provider quota errors faithfully, avoid retries that could repeat side effects, and never promise that a quota increase is guaranteed or free without current provider confirmation.

The current backend does not implement a verified cross-account quota dashboard, quota watcher, or automatic quota allocation system. Do not rely on older examples of `social-bridge quota` commands; they are not part of the current CLI contract.
