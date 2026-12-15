# Grove office migration and scheduled network tests

Move Nextcloud and Collabora to Grove while retaining both HTTPS hostnames and the existing Nextcloud accounts, files, and settings. Run Recyclarr from its Grove-owned project in preview mode.

Schedule Recyclarr previews at 05:20 and 17:20 Grove time. Send each result to Uptime Kuma and alert on a failure or 14 hours without a heartbeat.

Measure home-to-public internet performance on a schedule and retain timestamped results in Speedtest Tracker. Use the native Ookla scheduler when an OpenSpeedTest endpoint capable of native result import is unavailable.
