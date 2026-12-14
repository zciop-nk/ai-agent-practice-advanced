"""Exact pinned public PDF allowlist, TLS, no redirects, no credential or arbitrary URL."""
import hashlib
from http.client import HTTPSConnection
from urllib.parse import urlsplit

HOST="raw.githubusercontent.com"
PREFIX="/jsvine/pdfplumber/af4c1b149d736e876197c345a6b0378d17b3d189/tests/pdfs/"
BLOBS={
 "table-curves-example.pdf":"3a309e81602011404e064b15817f2547a7fc0856",
 "federal-register-2020-17221.pdf":"f2b551e882cf623035d3f15c1b3d4f2c8020d4b4",
 "figure_structure.pdf":"2a90e125c8490a11d9df4655d968b4e3d56ce8b9",
 "image_structure.pdf":"563b7a65efe54f0b25afb1c15c40a401ff6bbb6b",
 "annotations-rotated-90.pdf":"fd7220d699b184e078b93053fec19fdf0e9b5357",
}

def source_path(url,blob):
    u=urlsplit(url)
    name=u.path.removeprefix(PREFIX)
    if name not in BLOBS or BLOBS[name]!=blob or url!="https://"+HOST+PREFIX+name:
        raise ValueError("unapproved public PDF source")
    return PREFIX+name

def fetch_public_pdf(url,blob):
    path=source_path(url,blob)
    conn=HTTPSConnection(HOST,timeout=25)
    try:
        conn.request("GET",path,headers={"Accept":"application/pdf, application/octet-stream","Accept-Encoding":"identity","User-Agent":"starter-kit-public-fixture"})
        with conn.getresponse() as response:
            if response.status!=200:raise ValueError("public PDF HTTP status")
            data=response.read(1_000_001)
    finally:conn.close()
    if len(data)>1_000_000 or not data.startswith(b"%PDF-"):raise ValueError("unexpected PDF")
    if hashlib.sha1(f"blob {len(data)}\0".encode()+data,usedforsecurity=False).hexdigest()!=blob:raise ValueError("source revision mismatch")
    return data
