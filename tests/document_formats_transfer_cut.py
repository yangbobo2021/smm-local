"""Preserve real transport receipts; inject one loss only after a real ACK."""
import hashlib
import json
import os
from pathlib import Path


def install():
    from smm_local import federation
    target = Path(os.environ['SMM_008_TRANSFER_WIRE'])
    cut = Path(os.environ['SMM_008_TRANSFER_CUT'])
    original = federation._request
    binary = federation._request_binary
    def record(value):
        with target.open('a', encoding='utf-8', newline='\n') as output:
            output.write(json.dumps(value, ensure_ascii=False) + '\n')
    def request(config, route, payload=None):
        try:
            response = original(config, route, payload)
        except federation.HubUnavailable as error:
            cause = error.__cause__
            body = cause.read(4097) if hasattr(cause, 'read') else b''
            record({'kind': 'json-error', 'route': route, 'request': payload,
                    'status': error.status, 'message': str(error),
                    'code': getattr(error, 'code', None),
                    'body': body[:4096].decode('utf-8', errors='replace')})
            raise
        record({'kind': 'json', 'route': route, 'request': payload, 'response': response})
        return response
    def part(config, route, raw=None, **kwargs):
        response = binary(config, route, raw, **kwargs)
        record({'kind': 'part', 'route': route, 'bytes': len(raw) if raw else 0,
                'sha256': hashlib.sha256(raw).hexdigest() if raw else None, 'response': response})
        if cut.exists() and route.endswith('/raw/0') and len(raw) == 1024 ** 2:
            cut.unlink()
            cut.with_suffix('.receipt.json').write_text(json.dumps(
                {'route': route, 'actual_ack': response, 'injection': 'client exception after real ACK; not an OS network disconnect'}), encoding='utf-8')
            raise federation.HubUnavailable('task injected interruption after actual raw ACK')
        return response
    federation._request = request
    federation._request_binary = part
