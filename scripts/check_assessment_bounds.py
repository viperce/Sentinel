"""Measure bounded synthetic LibreNMS assessments; no live or file inputs.

Run from any directory: python3 /checkout/scripts/check_assessment_bounds.py
The JSON report contains fingerprints and sizes, never the large assessment.
These are stress samples, not a proof of the mathematically largest document.
"""
from __future__ import annotations

from copy import deepcopy
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sentinel import librenms as ln

PROPOSED_ASSESSMENT_BYTES = 128 * 1024 * 1024


def compact(value, ascii=True):
    return json.dumps(value, ensure_ascii=ascii, allow_nan=False, sort_keys=True,
                      separators=(',', ':')).encode('ascii' if ascii else 'utf-8')


def token(prefix, number=0):
    return (prefix + str(number)).ljust(64, 'x')


def fixture(kind, pad=True, context=True):
    # 32 attempts x 63 records + 32 attempts x 62 records = exactly 4,000.
    char = '\U0001f642'
    ids = lambda i: str(ln.MAX_NATIVE_ID - i)
    def item(i):
        if kind == 'faults':
            return dict(id=ids(i), device_id=ids(0), rule_id=ids(0),
                        entity_id=ids(0), entity_type=char * 256,
                        entity_key=char * 256, state='2', open='1', alerted='5',
                        timestamp='9999-12-31 23:59:59.999999',
                        last_seen='9999-12-31 23:59:59.999999',
                        first_seen='9999-12-31 23:59:59.999999')
        return dict(device_id=ids(i), hostname=char * 255, status=1, ignore=1,
                    disabled=1, last_polled='1970-01-01T14:00:00.000000+14:00',
                    last_discovered='9999-12-31T09:59:59.999999-14:00',
                    last_ping='9999-12-31T09:59:59.999999-14:00',
                    last_poll_attempted=None)
    bodies = {}
    paths = []
    counts = (63, 63, 62, 62)
    for b, n in enumerate(counts):
        path = token('body', b) + '.json'
        paths.append(path)
        raw = compact({'status':'ok','count':n,ln.ARRAYS[kind]:[item(i) for i in range(n)]}, False)
        if pad:
            assert len(raw) <= ln.MAX_BODY_BYTES
            raw += b' ' * (ln.MAX_BODY_BYTES - len(raw))
        bodies[path] = raw
    configs = [{'version':v, 'generation':token('generation',v),
        'visibility_profile':token('visibility',v), 'request_profile':ln.REQUEST_PROFILE,
        'fault_time_basis':'UTC','freshness_policy':{'profile':'poll-age-v1','max_poll_age_seconds':604800}}
        for v in range(1,17 if context else 2)]
    lifecycle=[{'revision':1,'operation':'register','after_sequence':0,'configuration_version':1}]
    for v in range(2,len(configs)+1):
        lifecycle.append({'revision':len(lifecycle)+1,'operation':'configure','after_sequence':0,'configuration_version':v})
    if context:
        for _ in range(8):
            for op in ('retire','reactivate'):
                lifecycle.append({'revision':len(lifecycle)+1,'operation':op,'after_sequence':0,'configuration_version':16})
    attempts=[]
    for a in range(1,65):
        path=paths[(a-1)//16]
        body=bodies[path]
        attempts.append({'sequence':a,'attempt_id':token('attempt',a),
            'configuration_version':len(configs),'lifecycle_revision':len(lifecycle),
            'endpoint':kind,'request':deepcopy(ln.REQUESTS[kind]),
            'started_at':'9999-12-31T09:59:59.999999-14:00',
            'finished_at':'9999-12-31T09:59:59.999999-14:00',
            'transport_status':'complete','completion_provenance':'fixture-author-assertion',
            'http_status':200,'failure_code':None,'retry_of':None if a==1 else token('attempt',a-1),
            'body':{'path':path,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}})
    manifest={'schema':'sentinel.librenms.recording','schema_version':1,'execution':'synthetic',
        'provenance':{'fixture_author':token('author'),'declaration':'entirely_synthetic','contains_real_data':False},
        'upstream':deepcopy(ln.UPSTREAM),'scope':token('scope'),'source_instance':token('source'),
        'configurations':configs,'lifecycle':lifecycle,'attempts':attempts}
    return compact(manifest), bodies


def reallocate(raw, bodies, *, history=False):
    """Keep 4,000 projections while allocating room for rejection/history.

    All fixtures are generated here as explicit synthetic data. A query outside
    the pinned request contract is recorded as rejected, never as coverage.
    """
    manifest = json.loads(raw)
    paths = list(bodies)
    original_item = json.loads(bodies[paths[0]])['alerts'][0]
    sizes = (67, 67, 67, 47) if history else (64, 64, 64, 32)
    for path, size in zip(paths, sizes):
        items = [dict(original_item, id=str(ln.MAX_NATIVE_ID - i)) for i in range(size)]
        body = compact({'status': 'ok', 'count': size, 'alerts': items}, False)
        bodies[path] = body + b' ' * (ln.MAX_BODY_BYTES - len(body))
    attempts = manifest['attempts']
    accepted_count = 60 if history else 63
    offset = 1 if history else 0
    if history:
        attempts[0].update(transport_status='failed', failure_code='timeout', body=None)
    for i in range(accepted_count):
        path = paths[3 if i == accepted_count - 1 else i % 3]
        attempts[offset+i]['body'] = {'path': path, 'bytes': len(bodies[path]),
                                     'sha256': hashlib.sha256(bodies[path]).hexdigest()}
    rejected = attempts[offset+accepted_count]
    rejected.update(body=None, retry_of=None)
    query_keys = ('type', 'order', 'state', 'severity', 'rule', 'rule_id', 'page', 'limit', 'offset', 'cursor')
    rejected['request']['query'] = {key: '\U0001f642' for key in query_keys}
    if history:
        attempts[-2:] = [deepcopy(attempts[0]), deepcopy(attempts[1])]
    # UTF-8 has four bytes per selected astral character. The canonical JSON
    # has twelve ASCII bytes per character. Fill the allowed query values until
    # the next character would exceed the unchanged manifest byte limit.
    for key in query_keys:
        while len(rejected['request']['query'][key]) < 256:
            rejected['request']['query'][key] += '\U0001f642'
            if len(compact(manifest, False)) > ln.MAX_MANIFEST_BYTES:
                rejected['request']['query'][key] = rejected['request']['query'][key][:-1]
                break
    raw = compact(manifest, False)
    assert len(raw) <= ln.MAX_MANIFEST_BYTES
    return raw, bodies


def metric(value, *, ascii=True, pretty=False):
    """Count/hash the exact encoder output without joining a large byte string."""
    encoder = json.JSONEncoder(ensure_ascii=ascii, allow_nan=False, sort_keys=True,
        **({'indent': 2} if pretty else {'separators': (',', ':')}))
    count, digest = 0, hashlib.sha256()
    for part in encoder.iterencode(value):
        data = part.encode('ascii' if ascii else 'utf-8')
        count += len(data)
        digest.update(data)
    if pretty:
        count += 1
        digest.update(b'\n')
    return {'bytes': count, 'sha256': digest.hexdigest()}


def measure(name, kind, variant=None):
    raw, bodies = fixture(kind)
    if variant in {'query', 'history'}:
        raw, bodies = reallocate(raw, bodies, history=variant == 'history')
    # Original bytes matter: exact-limit legal whitespace is retained through
    # the manifest-file hash, not copied into its parsed semantic document.
    unpadded_manifest_bytes = len(raw)
    raw += b' ' * (ln.MAX_MANIFEST_BYTES - len(raw))
    result={'case':name,'kind':kind,'manifest_bytes':len(raw),
       'manifest_content_bytes':unpadded_manifest_bytes,
       'body_bytes':{p:len(b) for p,b in bodies.items()},
       'manifest_sha256':hashlib.sha256(raw).hexdigest(),
       'body_sha256':{p:hashlib.sha256(b).hexdigest() for p,b in bodies.items()}}
    started=time.monotonic()
    assessment=ln.assess_recording(raw,bodies)
    result.update(status='accepted',counts=assessment['counts'])
    assert assessment['counts']['observations']==4000
    accepted, failed, rejected, replays = {'query': (63,0,1,0), 'history': (60,1,1,2)}.get(variant, (64,0,0,0))
    assert assessment['counts']['accepted']==accepted
    assert assessment['counts']['failed']==failed and assessment['counts']['rejected']==rejected
    assert assessment['counts']['replays']==replays
    assert assessment['coverage']=={'population':'unknown','transitions':'unknown','cross_endpoint_snapshot':False}
    assert assessment['incident_actions']==[]
    assert assessment['upstream_authenticated'] is False
    assert assessment['synthetic_origin_verified'] is False
    assert assessment['manifest_file_sha256'] == result['manifest_sha256']
    for observation in assessment['observations']:
        reference = observation['raw_reference']
        assert reference['sha256'] == result['body_sha256'][reference['path']]
        assert reference['bytes'] == len(bodies[reference['path']])
    if variant == 'history':
        assert assessment['receipts'][0]['first_successful_attempt'] is None
        assert assessment['receipts'][-2]['replay_of_entry'] == 1
        assert assessment['receipts'][-2]['first_successful_attempt'] is None
        assert assessment['receipts'][-1]['replay_of_entry'] == 2
        assert assessment['receipts'][-1]['observation_ids'] == []
    result['canonical_observation_bytes']={str(i):len(compact(assessment['observations'][i])) for i in (0,62,63,3999)}
    result['canonical_ascii'] = metric(assessment)
    result['compact_utf8'] = metric(assessment, ascii=False)
    result['pretty_ascii_with_newline'] = metric(assessment, pretty=True)
    result['canonical_minus_utf8_bytes'] = result['canonical_ascii']['bytes'] - result['compact_utf8']['bytes']
    result['canonical_components'] = {key: metric(assessment[key])['bytes']
        for key in ('manifest', 'receipts', 'observations')}
    for encoding in ('canonical_ascii', 'compact_utf8', 'pretty_ascii_with_newline'):
        assert result[encoding]['bytes'] <= PROPOSED_ASSESSMENT_BYTES
    result['proposed_limit_remaining_pretty_bytes'] = PROPOSED_ASSESSMENT_BYTES - result['pretty_ascii_with_newline']['bytes']
    result['elapsed_seconds']=round(time.monotonic()-started,6)
    return result


def capacity_refusals():
    """Deliberate invalid-input probes; refusal is the expected success result."""
    records = []
    for kind, expected in (('manifest_plus_one', 'manifest_bytes_limit'),
                           ('body_plus_one', 'body_bytes_limit'),
                           ('item_plus_one', 'canonical_item_bytes_limit'),
                           ('occurrences_above_4000', 'total_items_limit')):
        raw, bodies = fixture('faults')
        manifest = json.loads(raw)
        path = next(iter(bodies))
        if kind == 'manifest_plus_one':
            raw += b' ' * (ln.MAX_MANIFEST_BYTES + 1 - len(raw))
        elif kind == 'body_plus_one':
            bodies[path] += b' '
        else:
            document = json.loads(bodies[path])
            if kind == 'item_plus_one':
                item = document['alerts'][0]
                item['bounded_unknown_field'] = ''
                item['bounded_unknown_field'] = 'x' * (ln.MAX_ITEM_BYTES + 1 - len(compact(item)))
                assert len(compact(item)) == ln.MAX_ITEM_BYTES + 1
            else:
                document['alerts'].append(dict(document['alerts'][0], id=str(ln.MAX_NATIVE_ID - 1000)))
                document['count'] += 1
            data = compact(document, False)
            bodies[path] = data + b' ' * (ln.MAX_BODY_BYTES - len(data))
            for attempt in manifest['attempts']:
                if attempt['body']['path'] == path:
                    attempt['body']['sha256'] = hashlib.sha256(bodies[path]).hexdigest()
            raw = compact(manifest)
        try:
            ln.assess_recording(raw, bodies)
        except ln.RecordingError as exc:
            assert exc.code == expected, (kind, exc.code, expected)
            records.append({'case': kind, 'expected': expected, 'observed': exc.code,
                            'status': 'expected_refusal'})
        else:
            raise AssertionError(f'capacity input unexpectedly accepted: {kind}')
    return records


def validate_largest_sample():
    """Exercise the real validator once; no patched lower cap or named code."""
    from sentinel.execution_provenance import (
        MAX_ASSESSMENT_BYTES, MAX_CANONICAL_BYTES, validate_provenance,
    )
    assert MAX_ASSESSMENT_BYTES == MAX_CANONICAL_BYTES == PROPOSED_ASSESSMENT_BYTES
    raw, bodies = fixture('faults')
    raw, bodies = reallocate(raw, bodies, history=True)
    raw += b' ' * (ln.MAX_MANIFEST_BYTES - len(raw))
    assessment = ln.assess_recording(raw, bodies)
    expected_canonical = metric(assessment)
    artifact = (json.dumps(assessment, ensure_ascii=True, allow_nan=False,
                           sort_keys=True, indent=2) + '\n').encode('ascii')
    del assessment
    original_bodies = {path: hashlib.sha256(body).hexdigest() for path, body in bodies.items()}
    started = time.monotonic()
    result = validate_provenance(None, artifact, raw, bodies, reassess=True)
    assert result['validation'] == {
        'artifact_binding': 'measured',
        'assessment_semantics': 'reproduced_by_current_verifier',
        'module_inventory': 'not_declared',
    }
    assert result['assessment_canonical'] == expected_canonical
    assert result['producer_build'] == {'status': 'unknown'}
    assert result['historical_ingestion_build'] == {'status': 'unknown'}
    assert result['current_verifier']['build'] == {'status': 'unknown'}
    assert result['current_verifier']['automatic_build_capture'] is False
    assert all(value is False for value in result['assurance'].values())
    assert result['subject']['accounting']['observations'] == 4000
    assert {path: hashlib.sha256(body).hexdigest() for path, body in bodies.items()} == original_bodies
    return {'status': 'passed', 'case': 'faults_failure_retry_replay_query',
        'patched_limits': False, 'elapsed_seconds': round(time.monotonic() - started, 6),
        'runtime_file_sha256': hashlib.sha256((ROOT/'sentinel/execution_provenance.py').read_bytes()).hexdigest(),
        'result': result}

if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--validate-provenance', action='store_true',
        help='also inspect and reassess the largest sample through the real optional-provenance API')
    arguments = parser.parse_args()
    result={'schema':'sentinel.validation.assessment-bounds-experiment','schema_version':1,
        'proposed_assessment_bytes': PROPOSED_ASSESSMENT_BYTES,
        'claim': 'measured_synthetic_stress_samples_not_a_proven_global_maximum',
        'source_sha256':{p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
          for p in ('sentinel/librenms.py','sentinel/librenms_cli.py','sentinel/replay.py')},
        'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'cases':[measure('faults_all_limits', 'faults'), measure('devices_all_limits', 'devices'),
                 measure('faults_unicode_rejected_query', 'faults', 'query'),
                 measure('faults_failure_retry_replay_query', 'faults', 'history')],
        'capacity_probes': capacity_refusals()}
    if arguments.validate_provenance:
        result['provenance_validation'] = validate_largest_sample()
    print(json.dumps(result,indent=2,sort_keys=True))
