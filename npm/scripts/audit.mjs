import { spawnSync } from 'node:child_process';
import { pathToFileURL } from 'node:url';
import { npmRoot } from './lib.mjs';

// Known high advisories accepted for a limited time. Each entry is scoped to one installed path,
// states why it cannot be reached by this tooling, and expires so CI fails again for a fresh review.
export const acceptedAdvisories = [
  ...['GHSA-xjj6-f33q-929c', 'GHSA-2m5v-pch6-74hx', 'GHSA-qrxm-fqhp-jwvm'].map((id) => ({
    id,
    node: 'node_modules/npm/node_modules/undici',
    expires: '2027-01-09',
    reason: 'Bundled in the pinned npm 11.21.1 CLI and reached only through node-gyp; release tooling runs pack, '
      + 'publish, view and dist-tag, which fetch through make-fetch-happen. Private release tooling only, not shipped '
      + 'in LoomLoom npm packages or Go binaries.',
  })),
  ...[
    'GHSA-25mm-r35j-6hgm', 'GHSA-mhqm-9wj8-w7r4', 'GHSA-jmj2-9c5q-vw73', 'GHSA-hqgx-p3r3-2cfg',
    'GHSA-gvrf-jx37-rjv5', 'GHSA-6wwr-g865-f46r', 'GHSA-4pf9-5fpx-xmr6', 'GHSA-3wwj-8j6r-q339',
    'GHSA-98v3-7xjr-fg83', 'GHSA-wpwg-r92p-fjjh', 'GHSA-rgjp-p5j7-w36x', 'GHSA-qv2w-fc3h-pm27',
    'GHSA-mpg7-vg3p-wc3m', 'GHSA-ffhw-4r4q-5cwv', 'GHSA-7c32-79xj-j3jp', 'GHSA-72fp-85cc-g945',
    'GHSA-ph3c-p786-j4rp', 'GHSA-xm6h-2993-3ch9', 'GHSA-9hmx-4f52-v64x', 'GHSA-9239-v992-p74f',
    'GHSA-5qxq-cgm8-6j7r', 'GHSA-343g-5v7x-x325',
  ].map((id) => ({
    id,
    node: 'node_modules/npm/node_modules/tar',
    expires: '2027-01-09',
    reason: 'Bundled in the pinned npm CLI (checked 11.21.1, 11.21.3, and 12.2.3; no upstream npm release ships a '
      + 'patched node-tar yet). Private release tooling only operates on locally built, SHA-256 verified LoomLoom '
      + 'tarballs and never extracts untrusted archives.',
  })),
];

const blocking = new Set(['high', 'critical']);

// findBlockingAdvisories returns high or critical advisories not covered by a current acceptance.
// Entries whose `via` only names other packages are transitive and reported through those packages.
export function findBlockingAdvisories(report, today, accepted = acceptedAdvisories) {
  const findings = [];
  for (const [name, vulnerability] of Object.entries(report.vulnerabilities ?? {})) {
    for (const advisory of vulnerability.via ?? []) {
      if (typeof advisory !== 'object' || !blocking.has(advisory.severity)) continue;
      const id = String(advisory.url ?? '').split('/').pop();
      const nodes = vulnerability.nodes ?? [];
      const covered = nodes.length > 0 && nodes.every((node) => accepted.some(
        (entry) => entry.id === id && entry.node === node && today <= entry.expires));
      if (!covered) findings.push({ name, id, severity: advisory.severity, nodes, title: advisory.title });
    }
  }
  return findings;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const result = spawnSync('npm', ['audit', '--json', '--registry', 'https://registry.npmjs.org'],
    { cwd: npmRoot, encoding: 'utf8', timeout: 120000, shell: process.platform === 'win32' });
  let report;
  try {
    report = JSON.parse(result.stdout);
  } catch {
    console.error(`npm audit did not return JSON: ${result.error?.message ?? result.stderr}`);
    process.exit(1);
  }
  if (report.error) {
    console.error(`npm audit failed: ${report.error.summary ?? JSON.stringify(report.error)}`);
    process.exit(1);
  }
  const findings = findBlockingAdvisories(report, new Date().toISOString().slice(0, 10));
  for (const entry of acceptedAdvisories) {
    console.log(`accepted until ${entry.expires}: ${entry.id} at ${entry.node}`);
  }
  if (findings.length > 0) {
    for (const finding of findings) {
      console.error(`${finding.severity} ${finding.id} ${finding.name} (${finding.nodes.join(', ')}): ${finding.title}`);
    }
    process.exit(1);
  }
  console.log('npm audit: no unaccepted high or critical advisories');
}
