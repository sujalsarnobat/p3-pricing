"""Cross-platform runner, writing actual results only, and failing on any failed check."""
import subprocess
import sys
from pathlib import Path
from datetime import datetime, timezone

def main():
    report=Path(__file__).with_name('REPORT.md'); parts=['# Live harness report',datetime.now(timezone.utc).isoformat()]; failed=False
    for name in ('golden_run','determinism','publish_mid_load','redeem_race','load_p95','invariants'):
        print('Running '+name,flush=True)
        p=subprocess.run([sys.executable,'-m','harness.'+name],capture_output=True,text=True)
        output=p.stdout+p.stderr; print(output,flush=True); failed|=p.returncode!=0
        parts.extend([f'## {name}: '+('FAIL' if p.returncode else 'PASS'),'```text',output,'```'])
        report.write_text('\n\n'.join(parts),encoding='utf-8')
    return int(failed)
if __name__=='__main__': raise SystemExit(main())
