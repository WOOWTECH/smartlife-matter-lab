// Disposable process fixture only: no Smart Life, Matter, DNS or device controls.
import {writeFileSync} from 'node:fs';
const [mode, reportPath] = process.argv.slice(2);
if (!['term', 'ignore-term'].includes(mode) || !reportPath.startsWith('/data/local/tmp/')) {
  process.exit(2);
}
const save = status => writeFileSync(reportPath, JSON.stringify({pid:process.pid, status,
  scope:'cleanup_process_fixture_not_matter_or_app', mode}));
save('active');
process.on('SIGTERM', () => {
  if (mode === 'ignore-term') return;
  save('stopped');
  process.exit(0);
});
setInterval(() => {}, 1000);
