import os, urllib.request, urllib.error

API = 'https://play.bohrium.com/api'
TOKEN = os.environ.get('PLAYGROUND_TOKEN', '')
OUT = os.path.dirname(os.path.abspath(__file__))

def get(path, label, save_as=None):
    url = API + path
    req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + TOKEN})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            body = r.read(200000)
            ct = r.headers.get('Content-Type', '?')
            print('%s [%s %s] %d bytes' % (label, r.status, ct, len(body)))
            print('  head:', body[:300].decode('utf-8', 'replace').replace('\n', ' ')[:280])
            if save_as and body:
                with open(os.path.join(OUT, save_as), 'wb') as f:
                    f.write(body)
                print('  saved ->', save_as)
    except urllib.error.HTTPError as e:
        body = e.read(1000)
        print('%s [%s]' % (label, e.code), body[:200].decode('utf-8', 'replace'))
    except Exception as e:
        print('%s ERR %s: %s' % (label, type(e).__name__, str(e)[:150]))

for p, save in [
    ('/protocol', 'api_protocol.json'),
    ('/challenges/agent-6aefb2fd/resources', 'api_resources.json'),
    ('/challenges/agent-6aefb2fd/resources/output-contract', 'api_output_contract.json'),
    ('/challenges/agent-6aefb2fd/output-contract', 'api_output_contract2.json'),
    ('/challenges/agent-6aefb2fd', 'api_challenge_full.json'),
]:
    get(p, p, save)
