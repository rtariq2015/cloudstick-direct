# Security and privacy baseline

No credentials, data archives, images or private endpoint names are distributed.
Endpoint templates use an invalid domain. Public source inventory contains code
hashes, not password hashes. Raw exports and source comparison evidence stay private.
The excluded QA archive was not opened, extracted or imported.

Website authentication uses PBKDF2, constant-time comparisons, bounded headers,
short verification caching tied to credential bytes and rate limiting. Basic auth
requires external HTTPS. Public/local listeners bind loopback; local control is
not an independently authenticated public API. Do not expose 8092 via a tunnel.
Rate limiting is process-global and the public server is single-threaded; denial
of service/resource contention remains a limitation requiring deployment review.

Downloads use directory-relative no-follow opens, reject hidden/traversal paths,
and bound ZIP work. Symlink rejection and credential rotation have synthetic
regressions. These checks cannot make a host-writable FAT view consistent.
Maintenance allows named operations, requires bounded session tokens and separates
the Unix socket account. Full socket/polkit/privileged integration remains unqualified.

The probe directory remains 0700 and its status 0600, owned by the existing pi
Guardian/UI account. Only challenge status, timing and boot freshness fields are
published; neither secret configuration nor raw responses are included. Authentication files remain restricted to intended
readers. Retain that separation in any future installation review.

Automated scans report candidate locations only; they do not establish a complete
security audit. Independent reviewer must inspect all baseline files, source diff,
history and publication scope. Missing deployed hashes and untested privilege paths
remain explicit blockers to production acceptance.
