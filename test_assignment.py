import urllib.request, json

req = urllib.request.Request("http://127.0.0.1:5001/api/auth/login", 
                            data=json.dumps({"username": "admin", "password": "password"}).encode('utf-8'),
                            headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req) as res:
    token = json.loads(res.read())["data"]["access_token"]

# test GET assignments
req_get = urllib.request.Request("http://127.0.0.1:5001/api/assignments", headers={"Authorization": f"Bearer {token}"})
try:
    with urllib.request.urlopen(req_get) as r:
        print(r.getcode())
        data = json.loads(r.read())
        print(data['data'][0])
except Exception as e:
    print(e)
