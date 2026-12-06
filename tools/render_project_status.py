#!/usr/bin/env python3
"""Render/check the public status summary locally. No network or device access."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'docs/PROJECT-STATUS.json'
PAGE = ROOT / 'docs/PROJECT-STATUS.md'
START = '<!-- project-status-summary:start -->'
END = '<!-- project-status-summary:end -->'


def cell(value):
    return str(value).replace('|', '\\|').replace('\n', ' ')


def render(data):
    if data.get('schema_version') != 1 or data.get('project') != 'CloudStick Direct':
        raise ValueError('Unsupported status contract')
    stamp = data['updated_at']
    datetime.fromisoformat(stamp.replace('Z', '+00:00'))
    if not stamp.endswith('Z'):
        raise ValueError('Status update timestamp must be UTC Z')
    d, health = data['development'], data['operational_health']
    source = d['source_version']
    if not re.fullmatch('[0-9a-f]{40}', source['git_sha']):
        raise ValueError('Expected full verified project SHA')
    if not isinstance(d['pi_modified'], bool):
        raise ValueError('Pi-change field must be boolean')
    if (health['live_collection_enabled'] or health['automatic_refresh_enabled']
            or health['external_device_control_available']):
        raise ValueError('Current reporting contract permits no live collection/control')
    if health['mode'] != 'dated_read_only_snapshot_not_live':
        raise ValueError('Operational evidence must remain a non-live snapshot')
    if health['current_device_health'] != 'unknown_since_snapshot':
        raise ValueError('A historical snapshot cannot assert current device health')
    datetime.fromisoformat(health['snapshot_observed_at'].replace('Z', '+00:00'))
    for key in ('active_tasks', 'completed_work', 'remaining_work', 'automated_tests',
                'reviews', 'defects_and_blockers', 'required_owner_approvals', 'pull_requests'):
        if not isinstance(d[key], list) or not d[key]:
            raise ValueError('Missing status field: ' + key)
    if not d['next_action'] or not d['suggested_owner_prompt']:
        raise ValueError('Next action and owner prompt are required')
    prs = '; '.join(f"[PR #{p['number']}]({p['url']}) {p['state']} / "
                    f"{'DRAFT' if p['draft'] else 'ready'} → {p['base_branch']}"
                    for p in d['pull_requests'])
    reviews = '; '.join(f"{r['reviewer']} ({r['reviewed_sha'][:7]}): {r['result']}"
                        for r in d['reviews'])
    tests = '; '.join(f"{t['scope']}: " +
                     (f"{t['passed']} passed / {t['skipped']} skipped" if 'passed' in t
                      else 'reporting validation only; no app suite rerun')
                     for t in d['automated_tests'])
    rows = [
        ('Latest verified project commit', f"`{source['git_sha']}` — {source['sha_semantics']}"),
        ('Authorized branch / active PR', f"`{source['branch']}`; {prs}; nothing merged"),
        ('Active tasks', '; '.join(d['active_tasks'])),
        ('Completed tasks', '; '.join(d['completed_work'])),
        ('Remaining tasks', '; '.join(d['remaining_work'])),
        ('Source reconciliation', source['deployed_equivalence']),
        ('Automated test results', tests),
        ('CodeRabbit / Pullfrog / independent reviews', reviews),
        ('Outstanding defects and blockers', '; '.join(d['defects_and_blockers'])),
        ('Raspberry Pi modified?', '**Yes**' if d['pi_modified'] else '**No** — ' + d.get('pi_activity', 'no reporting access or modification')),
        ('Required owner approvals', '; '.join(d['required_owner_approvals'])),
        ('Exact recommended next action', d['next_action']),
        ('Suggested owner prompt', d['suggested_owner_prompt']),
        ('Attempt budgets', d['attempt_budget_state']),
    ]
    parts = [START, '## Latest Project Update for ChatGPT', '',
             f"**Updated:** {stamp} (UTC). **Milestone:** {d['milestone']}.",
             f"**Overall status:** {d['overall_status']}", '',
             '| Status field | Evidence at this update |', '|---|---|']
    parts += [f'| {cell(k)} | {cell(v)} |' for k, v in rows]
    parts += ['', '**Development status and device health are separate.**',
              f"Operational evidence is a **non-live snapshot from {health['snapshot_observed_at']}**; "
              'current device health is unknown outside those observations. No automated live collector, reporting refresh service or external device control is enabled.',
              'Historical physical user observations, simulation/disposable tests, source/configuration metadata and '
              'unverified claims are distinct evidence classes. No new hardware qualification is implied.', '',
              'Read [structured JSON](PROJECT-STATUS.json) for individual metrics, freshness/unknown values and reviewer SHAs; '
              '[next steps](NEXT-STEPS.md), [changelog](CHANGELOG.md), [known issues](KNOWN-ISSUES.md), '
              '[deployed evidence](DEPLOYED-BASELINE.md) and [integration assessment](STATUS-INTEGRATION.md) for detail.', '',
              'Until owner-approved merge, use this file on the authorized PR branch, not stale main-only documentation. '
              'Resolve the reporting commit from GitHub file history or [live PR commits](https://github.com/rtariq2015/cloudstick-direct/pull/2/commits); '
              'its own SHA is not embedded in itself and no follow-up commit is made only for self-reference.', '', END]
    return '\n'.join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true', help='Refresh only the marked Markdown summary')
    mode.add_argument('--check', action='store_true', help='Check schema/summary consistency (default)')
    args = parser.parse_args()
    data = json.loads(DATA.read_text())
    expected = render(data)
    page = PAGE.read_text()
    if page.count(START) != 1 or page.count(END) != 1:
        raise ValueError('Expected exactly one summary marker pair')
    first = page.index(START)
    last = page.index(END, first) + len(END)
    current = page[first:last]
    if args.write:
        PAGE.write_text(page[:first] + expected + page[last:])
        print('Updated marked Markdown summary from public JSON; no network/device action')
    elif current != expected:
        print('Status summary differs from JSON; run python3 tools/render_project_status.py --write', file=sys.stderr)
        return 1
    else:
        print('PASS public status contract and JSON/Markdown summary consistency')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError) as error:
        print('Status validation failed: ' + str(error), file=sys.stderr)
        sys.exit(1)
