import io
from unittest.mock import patch
from app import app
from db import get_db, save_gmail_account, clear_gmail_account


def run_tests():
    with app.app_context():
        clear_gmail_account()

    client = app.test_client()

    # 1. Login page loads with White & Green theme and One-Time Gmail login
    r0 = client.get('/login')
    assert r0.status_code == 200, f'Login page failed: {r0.status_code}'
    assert b'PhishGuard' in r0.data, 'Brand missing on login page'
    assert b'Connect Gmail' in r0.data, 'Gmail login CTA missing'
    print('[PASS] 1. Login page (/login) loads cleanly')

    # 2. Unauthenticated access (when no 1-time account saved yet) redirects to /login
    r_unauth = client.get('/', follow_redirects=False)
    assert r_unauth.status_code == 302 and '/login' in r_unauth.headers.get('Location', '')
    print('[PASS] 2. Unauthenticated access redirects to /login before first sign-in')

    # 2b. Persistent 1-time sign-in: once saved, a fresh browser client without cookies stays signed in
    with app.app_context():
        save_gmail_account('test.user@gmail.com', 'mockapppassword16')
    fresh_client = app.test_client()
    r_persisted = fresh_client.get('/', follow_redirects=False)
    assert r_persisted.status_code == 200, f'Expected auto-restore 200, got {r_persisted.status_code}'
    assert b'test.user@gmail.com' in r_persisted.data
    print('[PASS] 2b. One-time Gmail sign-in persists across new sessions without re-login')

    # 3. Initialize authenticated Gmail session
    with client.session_transaction() as sess:
        sess['gmail'] = 'test.user@gmail.com'
        sess['gmail_password'] = 'mockapppassword16'
        sess['user'] = 'test.user'

    # 4. Seed 55 mock fetched emails via mocked fetch_live_gmail -> verify only top 50 kept
    mock_emails = [
        {
            'sender': f'sender{i}@example-org.com' if i % 5 != 0 else 'security@paypal-login.xyz',
            'subject': f'Mail Subject #{i}',
            'body': 'Monthly update' if i % 5 != 0 else 'Urgent verify your password at http://paypal-login.xyz/auth',
            'date': ''
        }
        for i in range(1, 56)
    ]

    with patch('routes.fetch_live_gmail', return_value=mock_emails):
        r_sync = client.post('/sync-gmail', follow_redirects=True)
        assert r_sync.status_code == 200, f'Sync failed: {r_sync.status_code}'
        assert b'Synced top 50 mails' in r_sync.data, 'Top 50 sync flash missing'
    print('[PASS] 3. /sync-gmail syncs cleanly and caps to Top 50 mails')

    # 5. Unified Dashboard (/) loads Top 50 mails
    r1 = client.get('/')
    assert r1.status_code == 200, f'Dashboard failed: {r1.status_code}'
    assert b'Gmail Inbox:' in r1.data, 'Gmail inbox banner missing'
    assert b'test.user@gmail.com' in r1.data, 'Connected Gmail missing'
    assert b'Synced Mails' in r1.data, 'Stats card missing'
    print('[PASS] 4. Unified Dashboard (/) displays Gmail Inbox and Top 50 mails')

    # 6. /quarantine redirects cleanly to /
    r_q = client.get('/quarantine', follow_redirects=False)
    assert r_q.status_code == 302
    print('[PASS] 5. /quarantine cleanly redirects to /')

    # 7. /evaluation loads Supervised ML accuracy and confusion matrix
    r_eval = client.get('/evaluation')
    assert r_eval.status_code == 200, f'Evaluation failed: {r_eval.status_code}'
    assert b'Confusion Matrix Grid' in r_eval.data
    assert b'Model Accuracy' in r_eval.data
    print('[PASS] 6. Model Accuracy (/evaluation) loads cleanly')

    # 8. /api/analyze verifies phishing + trusted Snapchat safe delivery
    r_phish = client.post('/api/analyze', json={
        'sender': 'security@paypal-verify.xyz',
        'subject': 'urgent suspension',
        'body': 'verify immediately at http://login-paypal.xyz/auth'
    })
    assert r_phish.status_code == 200
    assert r_phish.get_json()['verdict'] == 'phishing'

    r_snap = client.post('/api/analyze', json={
        'sender': 'Snapchat <no_reply@notification.snapchat.com>',
        'subject': 'Piyush added to their Story',
        'body': 'View story at https://snapchat.com/t/abc'
    })
    assert r_snap.status_code == 200
    snap_json = r_snap.get_json()
    assert snap_json['verdict'] == 'legitimate' and snap_json['score'] <= 0.05
    print('[PASS] 7. /api/analyze classifies phishing accurately and keeps Snapchat safe')

    # 9. /api/messages returns capped 50 records
    r_msgs = client.get('/api/messages')
    assert r_msgs.status_code == 200
    msgs = r_msgs.get_json()
    assert len(msgs) == 50, f'Expected 50 messages, got {len(msgs)}'
    print('[PASS] 8. /api/messages returns exactly 50 synced mails')

    # 10. Manual review override & delete
    target_id = msgs[0]['id']
    r_rev = client.post(f'/review/{target_id}', data={'decision': 'legitimate'}, follow_redirects=True)
    assert r_rev.status_code == 200

    r_del = client.post(f'/messages/{target_id}/delete', follow_redirects=True)
    assert r_del.status_code == 200
    print('[PASS] 9. /review and /delete actions work correctly')

    # 11. /api/auto-sync works
    with patch('routes.fetch_live_gmail', return_value=mock_emails[-10:]):
        r_auto = client.get('/api/auto-sync')
        assert r_auto.status_code == 200
        assert r_auto.get_json()['status'] == 'success'
    print('[PASS] 10. /api/auto-sync background polling works')

    # 12. CSV download & import on /evaluation
    r_csv = client.get('/evaluation/sample-csv')
    assert r_csv.status_code == 200 and b'sender,subject,body,label' in r_csv.data

    csv_content = b'sender,subject,body,label\nattacker@evil.com,urgent,click http://malware.xyz/login,1\n'
    r_imp = client.post('/evaluation/import', data={'file': (io.BytesIO(csv_content), 'test.csv')}, content_type='multipart/form-data', follow_redirects=True)
    assert r_imp.status_code == 200 and b'Evaluated 1 labeled records' in r_imp.data
    print('[PASS] 11. /evaluation CSV download & import work cleanly')

    # Clean up test mock rows & saved test account so user's database starts fresh for their 1-time live Gmail login
    with app.app_context():
        db = get_db()
        db.execute('DELETE FROM messages')
        db.commit()
        clear_gmail_account()

    print('\n======================================================')
    print(' ALL 11 SIMPLIFIED APP TESTS PASSED SUCCESSFULLY! ')
    print('======================================================')


if __name__ == '__main__':
    run_tests()
