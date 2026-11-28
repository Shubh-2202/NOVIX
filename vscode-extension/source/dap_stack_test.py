import importlib.util
from pathlib import Path
p=Path(__file__).with_name('novix_dap.py')
spec=importlib.util.spec_from_file_location('novix_dap_test',p)
dap=importlib.util.module_from_spec(spec); spec.loader.exec_module(dap)
a=dap.Adapter(); a.program='/tmp/sample.nvx'; a.current_line=42
a.call_stack=[{'name':'outer','line':5},{'name':'middle','line':17},{'name':'inner','line':31}]
seen={}
def capture(req,body=None,success=True,message=None): seen.update(body or {})
dap.response=capture
a.handle({'seq':1,'command':'stackTrace','arguments':{}})
frames=seen['stackFrames']
assert [f['name'] for f in frames] == ['inner','middle','outer'], frames
assert [f['line'] for f in frames] == [42,17,5], frames
print('DAP_STACKTRACE_TEST=PASS')
print('FRAMES=',[(f['name'],f['line']) for f in frames])
