# CloudStick Direct

A lightweight, read-only USB file browser for Raspberry Pi, with browser-based remote access through zrok.

## Status

- V4.5: bulk ZIP downloads tested by the project owner on Raspberry Pi Zero 2 W.
- V4.6: PDF preview and date filtering candidate; device testing pending.
- Source import and reproducible installer pending review.

## Architecture

USB mass-storage gadget → read-only filesystem view → Python HTTP server bound to loopback → authenticated HTTPS tunnel.

## Safety and limitations

A read-only mount of a live USB backing image does not provide a consistent snapshot during concurrent host writes. Validate transfers using synthetic files; do not use this project for sensitive or regulated data without authorization and appropriate safeguards. Never commit credentials, tunnel tokens, live endpoint names, USB images, or actual reports.

## Roadmap

1. Import sanitized V4.5 baseline and tests.
2. Review and test V4.6 separately.
3. Validate file consistency, recovery, authentication, and resource limits.
4. Document reproducible installation and rollback.

This is a development project, not a production-ready medical-data service.
