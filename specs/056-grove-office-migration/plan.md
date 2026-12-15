# Implementation plan

Stage compatible application images and destination storage. Transfer user data to its final Grove paths, verify a separate Restic app-data recovery point, then quiesce the source writer for the final sync. Compare file data and database records before switching traffic. Keep the source application down while Grove owns writes and retain a rollback path based on the last accepted writer.

Use Cloudflare DNS and the Grove tunnel to reach a private Caddy origin. Prove endpoint identity, Nextcloud discovery, the Office route, and preservation of the existing hostname and TLS behavior.
