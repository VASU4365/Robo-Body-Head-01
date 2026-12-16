"""FastAPI bridge route smoke tests; run with python tests/test_bridge_api.py."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
import esp32_bridge.server.app as server_module

client = TestClient(server_module.app)


def main():
    assert client.get('/api/health').status_code == 200
    assert client.get('/').status_code == 200
    # Reset is intentionally used only in this test process; restore a clean state afterwards.
    client.post('/api/pair/reset')
    r = client.post('/api/pair/request', json={'device_id': 'test-device'})
    assert r.status_code == 200 and r.json()['status'] == 'PENDING', r.text
    r = client.post('/api/pair/accept')
    assert r.status_code == 200 and r.json()['status'] == 'APPROVED', r.text
    r = client.post('/api/pair/request', json={'device_id': 'test-device'})
    assert r.status_code == 200 and r.json()['status'] == 'APPROVED', r.text
    r = client.post('/api/device/heartbeat', json={'device_id': 'test-device'})
    assert r.status_code == 200 and r.json()['connected'] is True, r.text
    r = client.post('/api/pair/reject')
    assert r.status_code == 200 and r.json()['status'] == 'REJECTED', r.text
    r = client.post('/api/pair/request', json={'device_id': 'test-device'})
    assert r.status_code == 200 and r.json()['status'] == 'REJECTED', r.text
    client.post('/api/pair/reset')
    print('PASS: bridge health, dashboard, pairing persistence transitions, heartbeat, reject and reset')


if __name__ == '__main__':
    main()
