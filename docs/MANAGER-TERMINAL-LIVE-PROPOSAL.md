# Proposed bounded terminal qualification

**Not executed. Separate owner approval is required before any Pi connection.**

After local qualification and independent review succeed, test the existing
registered device through its independently pinned identity and private Tailscale
route. Use the existing loaded SSH key; do not unlock, add or replace keys, change
authentication, or fall back to another route.

Proposed limits: one explicitly opened session, no retry or automatic reconnect,
one device, at most two minutes, and these typed read-only commands only:

```sh
hostname
uptime
free -b
df -B1 /
cat /sys/class/thermal/thermal_zone0/temp
stty size
exit
```

Resize the window once before `stty size`. Verify readable output, responsive
input, the frozen device label, and explicit disconnect/owned-process cleanup.
Opening the connection must execute no application-supplied remote command.

Stop on unavailable existing-agent context, failed identity verification,
authentication failure, timeout, unexpected output or uncertain cleanup. Do not
repair the Pi or retry under this proposal. No sudo, installation, service/network
change, file transfer, patient/QA content, or backup/website operation is included.

Record only sanitized outcomes and counts. Review any screenshot before
publication; exclude actual addresses, usernames, host keys/fingerprints and
private device details. Normal SSH login/accounting may occur; no configuration
or application-data changes are requested.

The local terminal milestone does not authorize this proposal's execution.
