import urllib.request
import urllib.parse
from http.cookiejar import CookieJar
import json

# Setup session with cookies
cj = CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj), urllib.request.HTTPRedirectHandler())

# Login
login_data = urllib.parse.urlencode({'email': 'test@example.com', 'password': 'password'}).encode('utf-8')
login_req = urllib.request.Request('http://127.0.0.1:5000/login', data=login_data)

try:
    login_res = opener.open(login_req)
    print(f"Login Response URL: {login_res.geturl()}")
    print("Login cookies:", [c.name for c in cj])

    boundary = '----WebKitFormBoundary7MA4YWxkTrZu0gW'
    with open('test_receipt.jpg', 'rb') as f:
        img_data = f.read()

    body = (
        b'--' + boundary.encode('utf-8') + b'\r\n' +
        b'Content-Disposition: form-data; name="bill"; filename="test_receipt.jpg"\r\n' +
        b'Content-Type: image/jpeg\r\n\r\n' +
        img_data + b'\r\n' +
        b'--' + boundary.encode('utf-8') + b'--\r\n'
    )

    req = urllib.request.Request('http://127.0.0.1:5000/api/ocr/scan-expense-bill', data=body)
    req.add_header('Content-Type', 'multipart/form-data; boundary=' + boundary)

    try:
        response = opener.open(req)
        print('SUCCESS:')
        print(response.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        print(f'ERROR {e.code}:')
        print(e.read().decode('utf-8'))
        
except Exception as e:
    print(f"Exception: {e}")

