import json, os, subprocess, tempfile, pathlib, sys
SERVER=pathlib.Path(__file__).with_name('novix-language-server.js')
with tempfile.TemporaryDirectory(prefix='novix-lsp-') as td:
    root=pathlib.Path(td)
    (root/'utils.nvx').write_text('import novix.stdf\nfn greet(name) { out(name) }\n',encoding='utf8')
    main='import novix.stdf\nimport utils\nutils.greet("Shubh")\n'
    (root/'main.nvx').write_text(main,encoding='utf8')
    proc=subprocess.Popen(['node',str(SERVER)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    buf=b''
    def send(obj):
        raw=json.dumps(obj).encode();proc.stdin.write(f'Content-Length: {len(raw)}\r\n\r\n'.encode()+raw);proc.stdin.flush()
    def readmsg():
        nonlocal_dummy=None
        global buf
        while b'\r\n\r\n' not in buf: buf+=proc.stdout.read(1)
        head,buf=buf.split(b'\r\n\r\n',1);n=int([x for x in head.decode().split('\r\n') if x.lower().startswith('content-length:')][0].split(':')[1])
        while len(buf)<n:buf+=proc.stdout.read(n-len(buf))
        raw,buf=buf[:n],buf[n:];return json.loads(raw)
    send({'jsonrpc':'2.0','id':1,'method':'initialize','params':{'rootUri':root.as_uri()}})
    init=readmsg();assert init['result']['serverInfo']['version']=='1.8.0'
    send({'jsonrpc':'2.0','method':'initialized','params':{}})
    uri=(root/'main.nvx').as_uri();send({'jsonrpc':'2.0','method':'textDocument/didOpen','params':{'textDocument':{'uri':uri,'languageId':'novix','version':1,'text':main}}})
    notification=readmsg();assert notification['method']=='textDocument/publishDiagnostics'
    # Cross-file definition at the 'greet' identifier.
    line=2;character=len('utils.')+2
    send({'jsonrpc':'2.0','id':2,'method':'textDocument/definition','params':{'textDocument':{'uri':uri},'position':{'line':line,'character':character}}})
    definition=readmsg()['result'];assert definition and definition['uri']==(root/'utils.nvx').as_uri()
    send({'jsonrpc':'2.0','id':3,'method':'textDocument/completion','params':{'textDocument':{'uri':uri},'position':{'line':2,'character':12}}})
    comp=readmsg()['result'];assert any(x['label']=='greet' for x in comp['items'])
    send({'jsonrpc':'2.0','id':7,'method':'textDocument/references','params':{'textDocument':{'uri':uri},'position':{'line':2,'character':8},'context':{'includeDeclaration':True}}})
    refs=readmsg()['result'];assert len(refs)>=2
    send({'jsonrpc':'2.0','id':8,'method':'textDocument/rename','params':{'textDocument':{'uri':uri},'position':{'line':2,'character':8},'newName':'salute'}})
    rename=readmsg()['result'];assert rename and len(rename['changes'])==2
    send({'jsonrpc':'2.0','id':4,'method':'textDocument/semanticTokens/full','params':{'textDocument':{'uri':uri}}})
    sem=readmsg()['result'];assert sem['data']
    send({'jsonrpc':'2.0','id':5,'method':'textDocument/inlayHint','params':{'textDocument':{'uri':uri},'range':{'start':{'line':0,'character':0},'end':{'line':4,'character':0}}}})
    hints=readmsg()['result'];assert hints is not None
    send({'jsonrpc':'2.0','id':6,'method':'shutdown','params':{}});readmsg()
    send({'jsonrpc':'2.0','method':'exit','params':{}});proc.wait(timeout=5)
    assert proc.returncode==0
print('NOVIX LSP integration: initialize, diagnostics, cross-file definition, completion, semantic tokens, inlay hints, shutdown passed')
