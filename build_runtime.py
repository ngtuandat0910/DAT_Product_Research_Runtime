import pathlib, json, hashlib, zipfile, zlib
root=pathlib.Path("runtime/v3.1.1-r4")
out=pathlib.Path("dist")
out.mkdir(exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
files={p.relative_to(root).as_posix():p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}
assert len(files)==76,len(files)
assert sha(files["skills/dat-product-research/assets/dat-logo-user-20261129.png"])=="0837f3d51e6d695337558b608ef53ff1193f723aa4a02959e70b62bb0dba4fa5"
manifest={"edition":"3.1.1-r4-runtime","source_archive":"DAT_Product_Research_V3.1.1_R4_ONE_INSTALL.zip","source_sha256":"4278a4c74aed0f0f348c174c0266d316a88f507e2948385b14a30f94b578c314","files":{n:{"bytes":len(b),"sha256":sha(b)} for n,b in sorted(files.items())}}
data=(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n").encode()
print("Manifest SHA-256:",sha(data))
assert sha(data)=="1b8954398c60f6c50ddef3cfdf13f515497b80903c5f0e8c42b8a7ff9916b478","Source bytes differ from original; release blocked"
files["runtime-distribution.json"]=data
p=out/"DAT_Product_Research_Runtime_V3.1.1_R4.zip"
with zipfile.ZipFile(p,"w",compression=zipfile.ZIP_DEFLATED) as z:
    for n,b in sorted(files.items()):
        z.writestr(zipfile.ZipInfo(n,(2026,11,30,0,0,0)),b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
actual=sha(p.read_bytes())
print("ZIP bytes:",p.stat().st_size,"SHA-256:",actual,"zlib:",zlib.ZLIB_RUNTIME_VERSION)
assert actual=="4974ef239c8e09248211e9edd68c715554ea4cd5b17913aebc83449c4aebeccd","ZIP not byte-identical; release blocked"
assert p.stat().st_size==139270
with zipfile.ZipFile(p) as z:assert z.testzip() is None
(out/(p.name+".sha256")).write_text(actual+"  "+p.name+"\n")
print("Exact original ZIP verified.")
