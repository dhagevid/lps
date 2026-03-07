import urllib.request, json
try:
    req = urllib.request.Request("http://127.0.0.1:5001/api/auth/login", 
                                data=json.dumps({"username": "admin", "password": "password"}).encode('utf-8'),
                                headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as res:
        token = json.loads(res.read())["data"]["access_token"]

    req2 = urllib.request.Request("http://127.0.0.1:5001/api/assignments/12",
                                data=json.dumps({"line_id":1}).encode('utf-8'),
                                headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
                                method='PATCH')

    with urllib.request.urlopen(req2) as res2:
        print(res2.getcode())
        print(res2.read().decode())
except Exception as e:
    print(getattr(e, 'code', str(e)))
    if hasattr(e, 'read'):
        print(e.read().decode())
